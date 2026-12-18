"""GET /upload-url?contentType=image/jpeg

Returns a short-lived link the phone/browser can PUT a photo to, straight into S3:
    {"uploadUrl": "https://...", "key": "uploads/demo/2026-12-18/ab12cd34.jpg", "expiresIn": 300}

The frontend then does:
    fetch(uploadUrl, {method: "PUT", headers: {"Content-Type": contentType}, body: file})
and sends the "key" to POST /scan.
"""

import os
import uuid
from datetime import datetime, timezone

import boto3
from botocore.config import Config

from common import family_id, query_params, respond

BUCKET = os.environ.get("BUCKET_NAME", "local-bucket")
S3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"),
                  config=Config(signature_version="s3v4"))

EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/heic": "heic"}
EXPIRES = 300  # seconds


def handler(event, context=None):
    content_type = query_params(event).get("contentType") or "image/jpeg"
    if content_type not in EXTENSIONS:
        return respond(400, {"error": f"contentType must be one of {sorted(EXTENSIONS)}"})
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"uploads/{family_id(event)}/{day}/{uuid.uuid4().hex}.{EXTENSIONS[content_type]}"
    url = S3.generate_presigned_url(
        "put_object",
        Params={"Bucket": BUCKET, "Key": key, "ContentType": content_type},
        ExpiresIn=EXPIRES,
    )
    return respond(200, {"uploadUrl": url, "key": key, "contentType": content_type, "expiresIn": EXPIRES})
