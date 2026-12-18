"""Optional Strands Agents wrapper around extract.py.

Strands Agents is AWS's open-source agent SDK. Here it drives Gemini (not Bedrock, which is
blocked on our account) and exposes the envelope and invite readers as tools, so an agent can
read a photo and answer follow-up questions about it.

    pip install 'strands-agents[gemini]'
    GEMINI_API_KEY=... python agent.py envelope.jpg "Who gave the most?"

extract.py does not import this file, so the Lambda package does not need strands-agents.
"""

from __future__ import annotations

import json
import os
import sys

from strands import Agent, tool
from strands.models.gemini import GeminiModel

import extract


@tool
def read_envelope_photo(image_path: str) -> str:
    """Read handwritten wedding gift envelopes (moi/shagun) in a photo.

    Args:
        image_path: path to the photo on disk.

    Returns:
        JSON with an "envelopes" list: name, name_native, place, amount, amount_words,
        message, script, confidence and checks for each gift.
    """
    with open(image_path, "rb") as fh:
        return json.dumps(extract.extract_envelopes(fh.read()), ensure_ascii=False)


@tool
def read_invite_photo(image_path: str) -> str:
    """Read a wedding invitation card in a photo.

    Args:
        image_path: path to the photo on disk.

    Returns:
        JSON with couple, host_family, date (YYYY-MM-DD), venue, confidence and checks.
    """
    with open(image_path, "rb") as fh:
        return json.dumps(extract.extract_invite(fh.read()), ensure_ascii=False)


SYSTEM_PROMPT = (
    "You help an Indian family keep a private ledger of wedding gifts (moi/shagun). "
    "Use the tools to read photos. Never invent amounts. If a result has checks.needs_review, "
    "tell the user which fields to confirm. Any return-gift amount is a reference, not an obligation."
)


def make_agent() -> Agent:
    model = GeminiModel(
        client_args={"api_key": os.environ["GEMINI_API_KEY"]},
        model_id=os.environ.get("GEMINI_MODEL", extract.DEFAULT_MODELS[0]),
    )
    return Agent(model=model, tools=[read_envelope_photo, read_invite_photo], system_prompt=SYSTEM_PROMPT)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python agent.py <photo> [question]")
    question = sys.argv[2] if len(sys.argv) > 2 else "Read this envelope photo and summarise the gifts."
    make_agent()(f"Photo: {sys.argv[1]}\n{question}")
