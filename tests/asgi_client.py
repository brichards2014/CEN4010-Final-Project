"""Minimal ASGI test client. httpx is not required."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import urlsplit


class Response:
    def __init__(self, status: int, headers: dict, body: bytes):
        self.status_code = status
        self.headers = headers
        self.content = body

    def json(self):
        return json.loads(self.content)

    @property
    def text(self) -> str:
        return self.content.decode("utf-8")


class Client:
    def __init__(self, app):
        self.app = app

    def request(self, method: str, url: str, token: str | None = None, json_body=None, raw: bytes | None = None) -> Response:
        parts = urlsplit(url)
        body = raw if raw is not None else (json.dumps(json_body).encode() if json_body is not None else b"")
        headers = [(b"host", b"test"), (b"content-type", b"application/json")]
        if token:
            headers.append((b"authorization", ("Bearer " + token).encode()))
        scope = {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
            "scheme": "http", "path": parts.path, "raw_path": parts.path.encode(),
            "query_string": parts.query.encode(), "headers": headers,
            "client": ("t", 1), "server": ("test", 80), "root_path": "",
        }
        out = {"status": 500, "headers": {}, "body": b""}
        sent = {"done": False}

        async def receive():
            if not sent["done"]:
                sent["done"] = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            if message["type"] == "http.response.start":
                out["status"] = message["status"]
                out["headers"] = {k.decode(): v.decode() for k, v in message["headers"]}
            elif message["type"] == "http.response.body":
                out["body"] += message.get("body", b"")

        asyncio.run(self.app(scope, receive, send))
        return Response(out["status"], out["headers"], out["body"])

    def get(self, url, token=None):
        return self.request("GET", url, token)

    def post(self, url, token=None, json_body=None, raw=None):
        return self.request("POST", url, token, json_body, raw)
