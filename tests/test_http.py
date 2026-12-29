#
# <meta:header>
#   <meta:licence>
#     Copyright (c) 2026, University of Manchester (http://www.manchester.ac.uk/)
#
#     This information is free software: you can redistribute it and/or modify
#     it under the terms of the GNU General Public License as published by
#     the Free Software Foundation, either version 3 of the License, or
#     (at your option) any later version.
#
#     This information is distributed in the hope that it will be useful,
#     but WITHOUT ANY WARRANTY; without even the implied warranty of
#     MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#     GNU General Public License for more details.
#
#     You should have received a copy of the GNU General Public License
#     along with this program.  If not, see <http://www.gnu.org/licenses/>.
#   </meta:licence>
# </meta:header>
#
# AIMetrics: [
#     {
#     "timestamp": "2026-12-29T06:53:00",
#     "name": "@deepseek-ai/dsh",
#     "version": "0.2.2-rc.5",
#     "model": "deepseek-flash",
#     "contribution": {
#       "value": 100,
#       "units": "%"
#       }
#     },
#     {
#     "timestamp": "2026-12-29T07:09:00",
#     "name": "@deepseek-ai/dsh",
#     "version": "0.2.2-rc.5",
#     "model": "deepseek-flash",
#     "contribution": {
#       "value": 5,
#       "units": "%"
#       }
#     }
#   ]
#
"""HTTP-level tests against a local fake broker."""

from __future__ import annotations

import asyncio
import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastmcp import Client

from calycopis_broker_tools.config import ServerConfig
from calycopis_broker_tools.server import create_server
from calycopis_broker_tools.tools import STDOUT_CONNECTOR_KIND, BrokerTools
from conftest import (
    OFFER_SET_UUID,
    SESSION_UUID,
    make_offer_set,
    make_session,
)
from calycopis_openapi_client.models import IvoaSimpleSessionConnector


class FakeBrokerServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self) -> None:
        self.requests: list[tuple[str, str, str | None]] = []
        self.offer_set_payload = json.loads(make_offer_set().to_json())
        self.session_payload = json.loads(make_session().to_json())
        super().__init__(("127.0.0.1", 0), FakeBrokerHandler)


class FakeBrokerHandler(BaseHTTPRequestHandler):
    server_version = "FakeBroker/1.0"

    def log_message(self, format: str, *args: object) -> None:
        return

    def _record(self) -> None:
        self.server.requests.append(
            (
                self.command,
                self.path,
                self.headers.get("Authorization"),
            )
        )

    def _read_body(self) -> None:
        length = self.headers.get("Content-Length")
        if length:
            self.rfile.read(int(length))

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _text(self, status: int, payload: str) -> None:
        data = payload.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._record()
        if self.path == f"/offersets/{OFFER_SET_UUID}":
            self._json(200, self.server.offer_set_payload)
            return
        if self.path == f"/sessions/{SESSION_UUID}":
            self._json(200, self.server.session_payload)
            return
        if self.path == f"/sessions/{SESSION_UUID}/docker/stdout":
            self._text(200, "hello stdout\n")
            return
        if self.path == f"/sessions/{SESSION_UUID}/docker/stderr":
            self._text(200, "hello stderr\n")
            return
        self._json(404, {"title": "Not Found", "status": 404})

    def do_POST(self) -> None:
        self._record()
        self._read_body()
        if self.path == "/requests":
            self.send_response(303)
            self.send_header("Location", f"/offersets/{OFFER_SET_UUID}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == "/direct":
            self.send_response(303)
            self.send_header("Location", f"/sessions/{SESSION_UUID}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path == f"/sessions/{SESSION_UUID}":
            self._json(200, self.server.session_payload)
            return
        self._json(404, {"title": "Not Found", "status": 404})


@pytest.fixture
def fake_broker():
    server = FakeBrokerServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _basic_header(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def test_submit_follows_redirect_and_sends_basic_auth(fake_broker: FakeBrokerServer) -> None:
    config = ServerConfig(
        broker_url=f"http://127.0.0.1:{fake_broker.server_port}",
        username="alice",
        password="secret",
    )
    tools = BrokerTools(config)
    result = tools.submit_execution({})
    assert result["result"] == "YES"
    assert result["meta"]["uuid"] == str(OFFER_SET_UUID)
    assert [(method, path) for method, path, _ in fake_broker.requests] == [
        ("POST", "/requests"),
        ("GET", f"/offersets/{OFFER_SET_UUID}"),
    ]
    assert all(
        authorization == _basic_header("alice", "secret")
        for _, _, authorization in fake_broker.requests
    )


def test_get_session_uses_bearer_token(fake_broker: FakeBrokerServer) -> None:
    config = ServerConfig(
        broker_url=f"http://127.0.0.1:{fake_broker.server_port}",
        bearer_token="bearer-value",
    )
    tools = BrokerTools(config)
    result = tools.get_session(SESSION_UUID)
    assert result["meta"]["uuid"] == str(SESSION_UUID)
    assert fake_broker.requests[0][2] == "Bearer bearer-value"


def test_read_connector_returns_bounded_same_origin_text(
    fake_broker: FakeBrokerServer,
) -> None:
    connector = IvoaSimpleSessionConnector(
        kind=STDOUT_CONNECTOR_KIND,
        status="AVAILABLE",
        protocol="HTTP",
        location=f"/sessions/{SESSION_UUID}/docker/stdout",
    )
    fake_broker.session_payload = json.loads(make_session([connector]).to_json())
    config = ServerConfig(
        broker_url=f"http://127.0.0.1:{fake_broker.server_port}",
        username="alice",
        password="secret",
    )
    tools = BrokerTools(config)
    result = tools.read_connector(SESSION_UUID, "stdout", max_bytes=5)
    assert result["available"] is True
    assert result["content"] == "hello"
    assert result["truncated"] is True
    connector_request = fake_broker.requests[-1]
    assert connector_request[0] == "GET"
    assert connector_request[1] == f"/sessions/{SESSION_UUID}/docker/stdout"
    assert connector_request[2] == _basic_header("alice", "secret")


def test_direct_execution_follows_redirect(fake_broker: FakeBrokerServer) -> None:
    config = ServerConfig(
        broker_url=f"http://127.0.0.1:{fake_broker.server_port}",
        username="alice",
        password="secret",
    )
    tools = BrokerTools(config)
    result = tools.direct_execute({})
    assert result["meta"]["uuid"] == str(SESSION_UUID)
    assert [(method, path) for method, path, _ in fake_broker.requests] == [
        ("POST", "/direct"),
        ("GET", f"/sessions/{SESSION_UUID}"),
    ]


def test_protocol_read_tool_uses_fake_http_broker(
    fake_broker: FakeBrokerServer,
) -> None:
    config = ServerConfig(
        broker_url=f"http://127.0.0.1:{fake_broker.server_port}",
        username="alice",
        password="secret",
    )
    server = create_server(config)

    async def call() -> object:
        async with Client(server) as client:
            return await client.call_tool(
                "broker_get_offer_set",
                {"offer_set_uuid": str(OFFER_SET_UUID)},
            )

    result = asyncio.run(call())
    assert result.data["result"] == "YES"
    assert fake_broker.requests[0][0] == "GET"
