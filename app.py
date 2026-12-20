"""Serve the seating planner through an AWS Lambda Function URL."""

import base64
import json
from pathlib import Path

from party_seating import preview_family, read_family
from seating import (
    SeatingInputError, generate_plan, preview_rsvp, read_fixed_guests, read_guest, read_keep_apart, read_wedding,
)
from wedding_demo import winter_wedding


ROOT = Path(__file__).resolve().parent
MAX_BODY_BYTES = 256 * 1024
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

    if method == "GET" and path == "/winter-sample":
        return json_response(200, winter_wedding())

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
        keep_apart = read_keep_apart(payload.get("keepApart", []), guests)
        if path == "/plan":
            return json_response(200, generate_plan(guests, tables, keep_apart))

        assignments = payload.get("assignments")
        seat_numbers = payload.get("seatNumbers")
        fixed = read_fixed_guests(payload.get("seatedFamilies", []), assignments)
        if path == "/preview-rsvp":
            new_guest = read_guest(payload.get("newGuest"))
            if keep_apart or fixed or new_guest.needs_warmth or any(guest.needs_warmth for guest in guests):
                proposal = preview_family(guests, tables, assignments, [new_guest], keep_apart,
                                          fixed=fixed, seat_numbers=seat_numbers)
                if proposal["status"] == "ready":
                    best = proposal["options"][0]
                    moves = best["moves"]
                    proposal.update(guestTableId=best["guestTableId"], plan=best["plan"],
                                    move=moves[0] if len(moves) == 1 else None, moves=moves)
            else:
                proposal = preview_rsvp(guests, tables, assignments, new_guest, seat_numbers=seat_numbers)
            return json_response(200, proposal)
        family = read_family(payload.get("newGuests"))
        return json_response(200, preview_family(guests, tables, assignments, family, keep_apart,
                                                 fixed=fixed, seat_numbers=seat_numbers))
    except RequestTooLarge:
        return json_response(413, {"error": "The seating request is too large."})
    except SeatingInputError as error:
        return json_response(400, {"error": str(error)})
