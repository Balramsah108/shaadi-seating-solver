import base64
import json
import unittest

from app import MAX_BODY_BYTES, lambda_handler
from seating import read_keep_apart, read_wedding, validate_assignments


def invoke(method, path, *, body=None, encoded=False):
    return lambda_handler(
        {
            "rawPath": path,
            "requestContext": {"http": {"method": method}},
            "body": body,
            "isBase64Encoded": encoded,
        },
        None,
    )


class FunctionUrlTests(unittest.TestCase):
    def test_table_14_reserves_assigned_seats_and_gives_sita_the_next_open_seat(self):
        guests = [
            {"id": str(number), "name": name, "needsAccess": False, "prefersWarmth": False}
            for number, name in enumerate(["Aditi Iyer", "Arjun Iyer", "Dev Iyer", "Diya Iyer", "Ira Iyer"], start=1)
        ]
        table = {"id": "14", "name": "Heated Hall 14", "capacity": 10, "accessible": False, "warm": True}
        payload = {"guests": guests, "tables": [table]}
        initial = json.loads(invoke("POST", "/plan", body=json.dumps(payload))["body"])
        self.assertEqual(initial["seatNumbers"], {guest["id"]: index for index, guest in enumerate(guests, start=1)})
        self.assertEqual(initial["remainingSeats"], {"14": 5})

        payload.update(assignments=initial["assignments"], seatNumbers=initial["seatNumbers"],
                       newGuest={"id": "sita", "name": "Sita", "needsAccess": False, "prefersWarmth": False})
        response = invoke("POST", "/preview-rsvp", body=json.dumps(payload))
        self.assertEqual(response["statusCode"], 200)
        updated = json.loads(response["body"])["plan"]
        self.assertEqual(updated["assignments"]["sita"], "14")
        self.assertEqual(updated["seatNumbers"], {**initial["seatNumbers"], "sita": 6})

        payload["seatNumbers"] = {**initial["seatNumbers"], "1": 4, "4": 1, "5": 9}
        response = invoke("POST", "/preview-rsvp", body=json.dumps(payload))
        updated = json.loads(response["body"])["plan"]
        self.assertEqual(updated["seatNumbers"], {**payload["seatNumbers"], "sita": 5})

        for invalid in (True, 0, 11, 2):
            payload["seatNumbers"] = {**initial["seatNumbers"], "1": invalid}
            response = invoke("POST", "/preview-rsvp", body=json.dumps(payload))
            self.assertEqual(response["statusCode"], 400)

    def test_full_winter_wedding_and_late_family_preserve_all_requirements(self):
        payload = json.loads(invoke("GET", "/winter-sample")["body"])
        guests, tables = read_wedding(payload)
        pair = read_keep_apart(payload["keepApart"], guests)
        self.assertEqual(len(guests), 400)
        initial = json.loads(invoke("POST", "/plan", body=json.dumps(payload))["body"])
        self.assertEqual(initial["seatedCount"], 400)
        self.assertEqual(initial["warmthUnmet"], 86)
        validate_assignments(guests, tables, initial["assignments"], pair)
        self.assertNotEqual(*(initial["assignments"][member] for member in pair))

        payload.update(assignments=initial["assignments"], seatNumbers=initial["seatNumbers"], newGuests=[
            {"id": f"family-{number}", "name": f"Khanna {number}", "needsAccess": False, "prefersWarmth": True}
            for number in range(4)
        ])
        response = invoke("POST", "/preview-family", body=json.dumps(payload))
        self.assertEqual(response["statusCode"], 200)
        options = json.loads(response["body"])["options"]
        self.assertEqual([len(option["moves"]) for option in options], [0, 4])
        self.assertEqual([option["familyWarmthUnmet"] for option in options], [4, 0])
        family_ids = {guest["id"] for guest in payload["newGuests"]}
        updated_guests, _ = read_wedding({**payload, "guests": payload["guests"] + payload["newGuests"]})
        for option in options:
            plan = option["plan"]
            self.assertEqual(plan["seatedCount"], 404)
            self.assertEqual({plan["assignments"][member] for member in family_ids}, {option["guestTableId"]})
            validate_assignments(updated_guests, tables, plan["assignments"], pair)
            locations = {(table, plan["seatNumbers"][guest]) for guest, table in plan["assignments"].items()}
            self.assertEqual(len(locations), 404)
            for guest, table in initial["assignments"].items():
                if table == plan["assignments"][guest]:
                    self.assertEqual(plan["seatNumbers"][guest], initial["seatNumbers"][guest])

    def test_rejects_invalid_keep_apart_rule(self):
        payload = json.loads(invoke("GET", "/sample")["body"])
        for pair in (["g01", "g01"], ["g02", "missing"], [["g01"], "g02"]):
            payload["keepApart"] = pair
            self.assertEqual(invoke("POST", "/plan", body=json.dumps(payload))["statusCode"], 400)

    def test_get_serves_page_sample_data_and_photo(self):
        page = invoke("GET", "/")
        self.assertEqual(page["statusCode"], 200)
        self.assertIn("Shaadi Seating Solver", page["body"])
        sample = invoke("GET", "/sample")
        self.assertEqual(len(json.loads(sample["body"])["guests"]), 20)
        photo = invoke("GET", "/wedding-reception.webp")
        self.assertTrue(photo["isBase64Encoded"])
        self.assertEqual(photo["headers"]["Content-Type"], "image/webp")
        self.assertEqual(base64.b64decode(photo["body"])[8:12], b"WEBP")

    def test_function_url_round_trip_generates_and_previews(self):
        sample = invoke("GET", "/sample")["body"]
        plan = invoke("POST", "/plan", body=base64.b64encode(sample.encode()).decode(), encoded=True)
        self.assertEqual(plan["statusCode"], 200)
        assignments = json.loads(plan["body"])["assignments"]
        payload = json.loads(sample)
        payload["assignments"] = assignments
        payload["newGuest"] = {"id": "late", "name": "Ravi", "needsAccess": True, "prefersWarmth": True}
        preview = invoke("POST", "/preview-rsvp", body=json.dumps(payload))
        self.assertEqual(preview["statusCode"], 200)
        self.assertEqual(json.loads(preview["body"])["plan"]["assignments"]["late"], "A")

    def test_family_preview_returns_options_and_rejects_a_malformed_group(self):
        payload = json.loads(invoke("GET", "/sample")["body"])
        plan = invoke("POST", "/plan", body=json.dumps(payload))
        payload["assignments"] = json.loads(plan["body"])["assignments"]
        payload["newGuests"] = [
            {"id": f"family-{index}", "name": f"Guest {index}", "needsAccess": False, "prefersWarmth": index == 0}
            for index in range(4)
        ]
        preview = invoke("POST", "/preview-family", body=json.dumps(payload))
        self.assertEqual(preview["statusCode"], 200)
        options = json.loads(preview["body"])["options"]
        self.assertEqual([len(option["moves"]) for option in options], [0, 4])

        payload["newGuests"] = [payload["newGuests"][0]]
        self.assertEqual(invoke("POST", "/preview-family", body=json.dumps(payload))["statusCode"], 400)

    def test_bad_requests_return_a_json_error(self):
        cases = [
            ("POST", "/plan", "{bad json}", False, 400),
            ("POST", "/plan", "!bad base64", True, 400),
            ("POST", "/plan", "[" * 2000 + "]" * 2000, False, 400),
            ("POST", "/plan", " " * (MAX_BODY_BYTES + 1), False, 413),
            ("GET", "/missing", None, False, 404),
        ]
        for method, path, body, encoded, status in cases:
            with self.subTest(path=path, status=status):
                result = invoke(method, path, body=body, encoded=encoded)
                self.assertEqual(result["statusCode"], status)
                self.assertIn("error", json.loads(result["body"]))
