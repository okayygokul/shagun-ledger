"""A safer Gemini call for /scan: retries, model fallback and a hard time limit.

API Gateway gives up after 29 seconds ("Endpoint request timed out"), and Gemini's free tier
often answers 503 "high demand" or 429 "quota". This module replaces extract.py's
_generate() and call_gemini() (Hari's files are NOT edited; thanks.py's copy of call_gemini too)
with one that:

  * tries several models, moving to the next one when a model is busy, rate-limited or slow,
  * waits a little between tries (backoff),
  * gives every call its own timeout, and
  * always stops before the time budget runs out, raising GeminiBusy so /scan can
    return a clear "try again" error instead of timing out.

Use: gemini_call.install(seconds) at the start of each request.

Why not just use extract.py's own retries? They allow 30 s per try and several rounds, which is
right for the command line but far past API Gateway's 29 s limit.
"""

import os
import random
import sys
import time

import extract

# Hari's model list from extract.py first, then one extra fallback. GEMINI_MODEL (Lambda env var)
# is tried before all of them. A model that answers 404 is skipped automatically.
FALLBACK_MODELS = list(dict.fromkeys(list(getattr(extract, "DEFAULT_MODELS", [])) + [
    "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"]))
# Gemini refuses any per-request deadline under 10 s ("Minimum allowed deadline is 10s"),
# so every try gets at least MIN_CALL seconds. With a ~24 s budget that is 2 slow tries,
# or more when Gemini answers "busy" quickly.
FIRST_CALL_MAX = 13.0   # seconds; a normal envelope read takes 3-8 s
LATER_CALL_MAX = 11.0
MIN_CALL = 10.5         # never ask Gemini for less than this (10 s minimum + margin)
RETRY_CODES = {408, 429, 500, 502, 503, 504, 529}


class GeminiBusy(extract.ExtractionError):
    """Every model was busy / slow within the time budget. Safe to retry later."""


_deadline = None
_dead_models = set()   # models that returned 404 (retired); skipped until the next cold start
_use_thinking = True   # turned off if a model rejects the thinking setting


def install(seconds):
    """Start a new time budget and plug our call into extract.py (and thanks.py if loaded)."""
    global _deadline
    _deadline = time.monotonic() + seconds
    extract._generate = generate
    extract.call_gemini = call
    if "thanks" in sys.modules:
        sys.modules["thanks"].call_gemini = call


def models():
    env = os.environ.get("GEMINI_MODEL")
    names = ([env] if env else []) + [m for m in FALLBACK_MODELS if m != env]
    return [m for m in names if m not in _dead_models]


def _code(err):
    code = getattr(err, "code", None) or getattr(err, "status_code", None)
    try:
        return int(code)
    except (TypeError, ValueError):
        return None


def _is_timeout(err):
    name = type(err).__name__.lower()
    return "timeout" in name or "timed out" in str(err).lower()


def _config(schema, timeout_s, temperature=0):
    from google.genai import types

    kwargs = dict(
        temperature=temperature,
        response_mime_type="application/json",
        response_json_schema=schema,
        http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
    )
    if _use_thinking:
        # Reading an envelope needs little "thinking"; this makes Gemini 3.x much faster.
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="LOW")
    return types.GenerateContentConfig(**kwargs)


def generate(image_bytes, mime_type, prompt, schema):
    """Drop-in replacement for extract._generate (same arguments, returns a dict)."""
    from google.genai import types

    contents = [types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt]
    return call(contents, schema, temperature=0)


def call(contents, schema, temperature=0):
    """Drop-in replacement for extract.call_gemini (same arguments, returns a dict)."""
    global _use_thinking

    client = extract._get_client()
    deadline = _deadline or time.monotonic() + 24
    errors, attempt = [], 0

    while True:
        names = models()
        if not names:
            raise extract.ExtractionError("no Gemini model is available (all returned 404)")
        model = names[attempt % len(names)]
        left = deadline - time.monotonic()
        if left < MIN_CALL:
            break
        timeout = max(MIN_CALL, min(left - 0.3, FIRST_CALL_MAX if attempt == 0 else LATER_CALL_MAX))
        attempt += 1
        started = time.monotonic()
        try:
            resp = client.models.generate_content(model=model, contents=contents,
                                                  config=_config(schema, timeout, temperature))
            print(f"gemini ok model={model} attempt={attempt} {time.monotonic() - started:.1f}s")
            return extract._parse_json(resp.text or "")
        except extract.ExtractionError as err:  # bad JSON from this model: try another
            errors.append(f"{model}: {err}")
        except Exception as err:
            code, msg = _code(err), str(err)
            print(f"gemini fail model={model} code={code} {time.monotonic() - started:.1f}s {msg[:200]}")
            if code in (401, 403) or "API_KEY_INVALID" in msg:
                raise extract.ExtractionError("Gemini rejected the API key (check GEMINI_API_KEY)") from err
            if code == 404:
                _dead_models.add(model)
                continue
            if code == 400 and "think" in msg.lower() and _use_thinking:
                _use_thinking = False   # this model doesn't accept thinking_level: retry without
                attempt -= 1
                continue
            if code == 400:
                # Something this model didn't accept: skip it and try the next model straight away.
                errors.append(f"{model}: 400 {msg[:120]}")
                if len(errors) >= 2 * len(names):
                    raise extract.ExtractionError(f"Gemini refused the request: {msg[:200]}") from err
                continue
            errors.append(f"{model}: {'timeout' if _is_timeout(err) else code}")
            if _is_timeout(err):
                continue  # we already waited the whole timeout; try the next model right away
        # short backoff with jitter before the next try: ~0.5s, 1s, 2s (capped)
        pause = min(2.0, 0.5 * 2 ** (attempt - 1)) * random.uniform(0.7, 1.3)
        if deadline - time.monotonic() - pause < MIN_CALL:
            break
        time.sleep(pause)

    raise GeminiBusy("Gemini is busy right now (" + "; ".join(errors[-4:]) + ")")
