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
"""FastMCP protocol-level tests."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Callable

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from calycopis_broker_tools.server import TOOL_NAMES, create_server
from calycopis_broker_tools.config import ServerConfig
from conftest import SESSION_UUID


def _run(server: Any, callback: Callable[[Any], Any]) -> Any:
    async def wrapped() -> Any:
        async with Client(server) as client:
            return await callback(client)

    return asyncio.run(wrapped())


def test_protocol_lists_all_tools(config: ServerConfig, fake_client) -> None:
    server = create_server(config, lambda ignored: fake_client)
    tools = _run(server, lambda client: client.list_tools())
    assert {tool.name for tool in tools} == set(TOOL_NAMES)
    by_name = {tool.name: tool for tool in tools}
    assert by_name["broker_get_session"].annotations.read_only_hint is True
    assert by_name["broker_read_connector"].annotations.read_only_hint is True
    assert by_name["broker_submit_execution"].annotations.read_only_hint is False
    assert by_name["broker_set_session_phase"].annotations.read_only_hint is False


def test_protocol_calls_read_tool(config: ServerConfig, fake_client) -> None:
    server = create_server(config, lambda ignored: fake_client)

    async def call(client: Any) -> Any:
        return await client.call_tool(
            "broker_get_session",
            {"session_uuid": str(SESSION_UUID)},
        )

    result = _run(server, call)
    assert result.data["meta"]["uuid"] == str(SESSION_UUID)


def test_protocol_calls_write_tool(config: ServerConfig, fake_client) -> None:
    server = create_server(config, lambda ignored: fake_client)

    async def call(client: Any) -> Any:
        return await client.call_tool(
            "broker_set_session_phase",
            {"session_uuid": str(SESSION_UUID), "phase": "ACCEPTED"},
        )

    result = _run(server, call)
    assert result.data["kind"].endswith("scheduled-execution-session.yaml")
    assert fake_client.phase_calls


def test_protocol_maps_validation_error(config: ServerConfig, fake_client) -> None:
    def fail_session(session_uuid: Any) -> Any:
        raise ValueError("session could not be read")

    fake_client.get_session = fail_session
    server = create_server(config, lambda ignored: fake_client)

    async def call(client: Any) -> Any:
        return await client.call_tool(
            "broker_get_session",
            {"session_uuid": str(SESSION_UUID)},
        )

    with pytest.raises(ToolError) as captured:
        _run(server, call)
    payload = json.loads(str(captured.value))
    assert payload["error"]["kind"] == "validation-error"


def test_protocol_preserves_api_problem(config: ServerConfig, fake_client) -> None:
    from calycopis_openapi_client.exceptions import ApiException

    def fail_offer_set(offer_set_uuid: Any) -> Any:
        raise ApiException(
            status=404,
            reason="Not Found",
            body=json.dumps(
                {
                    "type": "urn:ivoa:calycopis:error:not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "no such offer set",
                }
            ),
        )

    fake_client.default_api.offer_set_select = fail_offer_set
    server = create_server(config, lambda ignored: fake_client)

    async def call(client: Any) -> Any:
        return await client.call_tool(
            "broker_get_offer_set",
            {"offer_set_uuid": "22222222-2222-4222-8222-222222222222"},
        )

    with pytest.raises(ToolError) as captured:
        _run(server, call)
    payload = json.loads(str(captured.value))
    assert payload["error"]["kind"] == "api-error"
    assert payload["error"]["status"] == 404
    assert payload["error"]["type"] == "urn:ivoa:calycopis:error:not-found"
