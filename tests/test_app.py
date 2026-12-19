import base64
import json
import unittest

from app import MAX_BODY_BYTES, lambda_handler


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
