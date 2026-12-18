"""Small helpers shared by all the Lambda functions."""

import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3

TABLE = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "local-table"))

CORS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}

# Until Cognito login is added (Saturday), everyone shares the "demo" family
# unless the frontend sends ?familyId=... or "familyId" in the body.
DEFAULT_FAMILY = "demo"


class _Encoder(json.JSONEncoder):
    """DynamoDB returns numbers as Decimal; turn them back into int/float."""

    def default(self, o):
        if isinstance(o, Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        return super().default(o)


def respond(status, body):
    return {
        "statusCode": status,
        "headers": CORS,
        "body": json.dumps(body, cls=_Encoder, ensure_ascii=False),
    }


def read_body(event):
    """Return the JSON body of an API Gateway request as a dict."""
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        import base64

        body = base64.b64decode(body).decode("utf-8")
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("body must be a JSON object")
    return data


def query_params(event):
    return event.get("queryStringParameters") or {}


def family_id(event, body=None):
    """Which family's ledger this request is for.

    Saturday: replace this with the Cognito user id from
    event["requestContext"]["authorizer"]["claims"]["sub"].
    """
    claims = (event.get("requestContext") or {}).get("authorizer", {}).get("claims") or {}
    if claims.get("sub"):
        return claims["sub"]
    fam = (body or {}).get("familyId") or query_params(event).get("familyId")
    return str(fam).strip() if fam else DEFAULT_FAMILY


def to_dynamo(data):
    """DynamoDB can't store float, so convert floats (confidence scores) to Decimal."""
    return json.loads(json.dumps(data), parse_float=Decimal)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_gift_id():
    # Starts with the time, so gifts come back from DynamoDB in time order.
    return f"{now_iso()}#{uuid.uuid4().hex[:8]}"
