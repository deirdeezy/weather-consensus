"""Development-only CloudKit Web Services. Protocol references in PUSH_ALERTS.md."""
import base64
from datetime import UTC, datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

FIELDS = ("placeID", "placeName", "kind", "level", "headline", "area", "issuedAt", "expiresAt", "sourceURL", "test")
RETRY = {"TRY_AGAIN_LATER", "ZONE_BUSY", "SERVICE_UNAVAILABLE", "THROTTLED", "REQUEST_RATE_LIMITED",
         "INTERNAL_ERROR"}


def signing_input(date, path, body):
    checksum = base64.b64encode(hashlib.sha256(body).digest()).decode("ascii")
    return f"{date}:{checksum}:{path}".encode("utf-8")


def sign(message, private_key):
    # Only the public request digest/path goes to a temporary file. The PEM
    # reaches OpenSSL through stdin, never via argv, a file or its environment.
    with tempfile.NamedTemporaryFile() as data:
        data.write(message)
        data.flush()
        result = subprocess.run(["openssl", "dgst", "-sha256", "-sign", "/dev/stdin", data.name],
                                input=private_key.encode(), capture_output=True, check=True,
                                timeout=5, env={"PATH": os.defpath})
    return base64.b64encode(result.stdout).decode("ascii")


def record(notice):
    fields = {k: {"value": notice[k]} for k in FIELDS}
    fields["test"]["type"] = "INT64"
    # CKQuery has no OR. Keep the official colour and index a second value
    # for subscriptions that include ends regardless of selected colour.
    fields["deliveryLevel"] = {"value": "ended" if notice["kind"] == "ended" else notice["level"]}
    fields["bodyPrefix"] = {"value": "Warning ended: " if notice["kind"] == "ended" else ""}
    return {"recordType": "WarningTransition", "recordName": notice["key"], "fields": fields}


def modify_body(records):
    return {"atomic": False, "operations": [{"operationType": "create", "record": r} for r in records]}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def transport(url, headers, body):
    request = Request(url, data=body, headers=headers, method="POST")
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as error:
        return error.code, dict(error.headers), error.read()


class Writer:
    def __init__(self, env, *, post=transport, sleep=time.sleep, clock=time.time, signer=sign):
        container = env["CLOUDKIT_CONTAINER"]
        if env["CLOUDKIT_ENVIRONMENT"] != "development" or not re.fullmatch(r"[A-Za-z0-9.-]+", container):
            raise ValueError("development container required")
        self.path = f"/database/1/{container}/development/public/records/"
        self.pem, self.key_id = env["CLOUDKIT_PRIVATE_KEY"], env["CLOUDKIT_KEY_ID"]
        self.post, self.sleep, self.clock, self.signer = post, sleep, clock, signer
        self.retry_at = {}

    def request(self, op, payload):
        path = self.path + op
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()
        date = datetime.fromtimestamp(self.clock(), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        headers = {"Content-Type": "application/json", "X-Apple-CloudKit-Request-KeyID": self.key_id,
                   "X-Apple-CloudKit-Request-ISO8601Date": date,
                   "X-Apple-CloudKit-Request-SignatureV1": self.signer(signing_input(date, path, body), self.pem)}
        status, response_headers, raw = self.post("https://api.apple-cloudkit.com" + path, headers, body)
        try:
            reply = json.loads(raw)
        except ValueError:
            reply = {}
        return status, {k.lower(): v for k, v in response_headers.items()}, reply

    @staticmethod
    def matches(result, expected):
        return (not result.get("serverErrorCode") and result.get("recordName") == expected["recordName"]
                and result.get("recordType") == expected["recordType"]
                and all(result.get("fields", {}).get(k, {}).get("value") == v["value"]
                        for k, v in expected["fields"].items()))

    def send(self, notices, eligible=lambda n: True):
        """Return confirmed names only. Bound attempts and total server delay."""
        self.retry_at.clear()
        pending = {n["key"]: n for n in notices}
        confirmed = set()
        for attempt in range(3):
            records = {k: record(n) for k, n in pending.items() if eligible(n)}
            if not records:
                break
            delay = 2 ** attempt
            try:
                status, headers, reply = self.request("modify", modify_body(records.values()))
                delay = max(delay, float(headers.get("retry-after", 0)), float(reply.get("retryAfter", 0)))
                if status == 429 or status >= 500:
                    retry = set(records)
                elif status != 200:
                    break
                else:
                    retry = set()
                    for result in reply.get("records", []):
                        k, error = result.get("recordName"), result.get("serverErrorCode")
                        if k not in records:
                            continue
                        if not error and result.get("recordType") == "WarningTransition":
                            confirmed.add(k)
                        elif error in ("CONFLICT", "ALREADY_EXISTS", "SERVER_RECORD_CHANGED"):
                            code, _, found = self.request("lookup", {"records": [{"recordName": k}]})
                            if code == 200 and any(self.matches(r, records[k]) for r in found.get("records", [])):
                                confirmed.add(k)
                        elif error in RETRY:
                            retry.add(k)
                            delay = max(delay, float(result.get("retryAfter", 0)))
            except (URLError, TimeoutError, ConnectionError):
                retry = set(records) - confirmed
            pending = {k: pending[k] for k in retry}
            if not pending:
                break
            if attempt == 2 or delay > 10:
                self.retry_at.update({k: self.clock() + delay for k in pending})
                break
            self.sleep(delay)
        return confirmed
