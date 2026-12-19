"""Run the Lambda handler on localhost without an AWS account."""

import argparse
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from app import MAX_BODY_BYTES, json_response, lambda_handler


class LocalHandler(BaseHTTPRequestHandler):
    emulator_port = None
    emulator_lock = Lock()

    def do_GET(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def invoke(self, event):
        if self.emulator_port is None:
            return lambda_handler(event, None)

        url = f"http://127.0.0.1:{self.emulator_port}/2015-03-31/functions/function/invocations"
        request = Request(url, data=json.dumps(event).encode(), headers={"Content-Type": "application/json"})
        try:
            # The emulator has one runtime and can only handle one invocation at a time.
            with self.emulator_lock, urlopen(request, timeout=10) as emulator:
                result = json.load(emulator)
            if isinstance(result, dict) and "statusCode" in result:
                return result
        except (OSError, ValueError):
            pass
        return json_response(502, {"error": "Could not get a response from the local AWS Lambda emulator."})

    def dispatch(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = -1

        if size < 0:
            result = json_response(400, {"error": "Invalid request length."})
        elif size > MAX_BODY_BYTES:
            result = json_response(413, {"error": "The seating request is too large."})
        else:
            result = self.invoke(
                {
                    "rawPath": urlsplit(self.path).path,
                    "requestContext": {"http": {"method": self.command}},
                    "body": base64.b64encode(self.rfile.read(size)).decode("ascii"),
                    "isBase64Encoded": True,
                }
            )

        body = result["body"]
        body = base64.b64decode(body) if result["isBase64Encoded"] else body.encode("utf-8")
        self.send_response(result["statusCode"])
        for name, value in result["headers"].items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--lambda-emulator-port", type=int, help="Use a local AWS Lambda emulator on this port.")
    args = parser.parse_args()
    LocalHandler.emulator_port = args.lambda_emulator_port
    with ThreadingHTTPServer(("127.0.0.1", args.port), LocalHandler) as server:
        backend = "local Python" if args.lambda_emulator_port is None else "AWS Lambda emulator"
        print(f"Shaadi Seating Solver is running at http://127.0.0.1:{server.server_port} ({backend})", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
