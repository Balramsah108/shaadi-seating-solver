"""Serve the seating planner through an AWS Lambda Function URL."""

import base64
import json
from pathlib import Path

from party_seating import preview_family, read_family
from seating import SeatingInputError, generate_plan, preview_rsvp, read_guest, read_wedding


ROOT = Path(__file__).resolve().parent
MAX_BODY_BYTES = 64 * 1024
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/sample": ("sample-wedding.json", "application/json; charset=utf-8"),
    "/wedding-reception.webp": ("wedding-reception.webp", "image/webp"),
}


class RequestTooLarge(ValueError):
    pass


def response(status, content_type, body, *, binary=False):
    return {
        "statusCode": status,
        "headers": {"Content-Type": content_type},
        "body": base64.b64encode(body).decode("ascii") if binary else body,
        "isBase64Encoded": binary,
    }


def json_response(status, body):
    return response(status, "application/json; charset=utf-8", json.dumps(body))


def read_json_body(event):
    body = event.get("body")
    if not isinstance(body, str):
        raise SeatingInputError("Send a JSON request body.")
    encoded = event.get("isBase64Encoded", False)
    length_limit = 4 * ((MAX_BODY_BYTES + 2) // 3) if encoded else MAX_BODY_BYTES
    if len(body) > length_limit:
        raise RequestTooLarge
    try:
        data = base64.b64decode(body, validate=True) if encoded else body.encode("utf-8")
    except ValueError as error:
        raise SeatingInputError("Send a valid JSON request body.") from error
    if len(data) > MAX_BODY_BYTES:
        raise RequestTooLarge
    try:
        return json.loads(data)
    except (ValueError, RecursionError) as error:
        raise SeatingInputError("Send a valid JSON request body.") from error


def lambda_handler(event, _context):
    method = event.get("requestContext", {}).get("http", {}).get("method")
    path = event.get("rawPath")

    if method == "GET" and path in ASSETS:
        filename, content_type = ASSETS[path]
        asset = ROOT / filename
        if content_type.startswith("image/"):
            return response(200, content_type, asset.read_bytes(), binary=True)
        return response(200, content_type, asset.read_text(encoding="utf-8"))

    if method != "POST" or path not in ("/plan", "/preview-rsvp", "/preview-family"):
        return json_response(404, {"error": "This page or action could not be found."})

    try:
        payload = read_json_body(event)
        guests, tables = read_wedding(payload)
        if path == "/preview-rsvp":
            new_guest = read_guest(payload.get("newGuest"))
            proposal = preview_rsvp(guests, tables, payload.get("assignments"), new_guest)
            return json_response(200, proposal)
        if path == "/preview-family":
            family = read_family(payload.get("newGuests"))
            proposal = preview_family(guests, tables, payload.get("assignments"), family)
            return json_response(200, proposal)
        return json_response(200, generate_plan(guests, tables))
    except RequestTooLarge:
        return json_response(413, {"error": "The seating request is too large."})
    except SeatingInputError as error:
        return json_response(400, {"error": str(error)})
