"""POST /scan -> read a photo with Hari's AI code (extract.py, Gemini).

Body (either a photo already in S3, or the photo itself as base64):
    {"key": "uploads/demo/...jpg", "kind": "envelope"}
    {"image": "<base64 or data:image/jpeg;base64,...>", "kind": "invite"}
Optional:
    "save": true      -> also store every envelope read as a gift in the ledger
    "familyId": "..." -> which ledger (until Cognito is added)
    "occasion", "date", "direction" -> copied onto saved gifts

Returns extract.py's JSON ({"envelopes": [...]} or the invite fields),
plus "saved": [...] when save is true.
"""

import base64
import binascii
import json
import os

import boto3

import extract
import gemini_call
from common import family_id, read_body, respond
from gifts import save_gift

BUCKET = os.environ.get("BUCKET_NAME", "local-bucket")
S3 = boto3.client("s3")


def load_image(body, fam=None):
    """Return (image_bytes, mime_type) from an S3 key or a base64 string.

    With fam, the key must be in that family's own upload folder (no peeking at others' photos).
    """
    if body.get("key"):
        key = str(body["key"])
        prefix = f"uploads/{fam}/" if fam else "uploads/"
        if not key.startswith(prefix) or ".." in key:
            raise ValueError("key must be a key returned by /upload-url")
        try:
            obj = S3.get_object(Bucket=BUCKET, Key=key)
        except S3.exceptions.NoSuchKey:
            raise ValueError("no photo at that key (did the upload finish?)")
        return obj["Body"].read(), obj.get("ContentType")
    image = body.get("image")
    if not image:
        raise ValueError("send either 'key' (from /upload-url) or 'image' (base64)")
    mime = body.get("mime_type")
    if image.startswith("data:"):
        header, _, image = image.partition(",")
        mime = mime or header[5:].split(";")[0]
    return base64.b64decode(image), mime


# API Gateway stops waiting at 29 s. Leave room for reading S3 and saving to DynamoDB.
GEMINI_BUDGET = 24.0


def handler(event, context=None):
    budget = GEMINI_BUDGET
    if context is not None:  # never run past the Lambda's own timeout either
        budget = min(budget, context.get_remaining_time_in_millis() / 1000 - 4)
    gemini_call.install(budget)
    try:
        body = read_body(event)
        kind = (body.get("kind") or "envelope").lower()
        if kind not in ("envelope", "invite"):
            raise ValueError("kind must be 'envelope' or 'invite'")
        image, mime = load_image(body, family_id(event, body))
        if mime and not mime.startswith(("image/", "application/pdf")):
            mime = None  # let extract.py detect it from the bytes

        if kind == "invite":
            result = extract.extract_invite(image, mime)
        else:
            result = extract.extract_envelopes(image, mime)

        if kind == "envelope" and body.get("save"):
            fam = family_id(event, body)
            extra = {k: body[k] for k in ("occasion", "event", "date", "direction") if body.get(k)}
            from gifts import list_gifts
            from households import assign_people
            people = assign_people(fam, list_gifts(fam))
            saved = []
            for env in result["envelopes"]:
                if env.get("name"):
                    saved.append(save_gift(fam, {**env, **extra, "photoKey": body.get("key")}, people))
            result["saved"] = saved

        return respond(200, result)
    except (ValueError, binascii.Error, json.JSONDecodeError) as err:
        return respond(400, {"error": str(err)})
    except gemini_call.GeminiBusy as err:
        print("GEMINI BUSY", err)
        return respond(503, {
            "error": "The AI reader is busy right now. Please try again in a few seconds.",
            "code": "AI_BUSY", "retryable": True, "detail": str(err)})
    except extract.ExtractionError as err:
        print("GEMINI ERROR", err)
        return respond(502, {"error": "The AI could not read this photo. Please try again.",
                             "code": "AI_FAILED", "retryable": "API key" not in str(err),
                             "detail": str(err)})
    except Exception as err:
        print("ERROR", repr(err))
        return respond(500, {"error": "server error"})
