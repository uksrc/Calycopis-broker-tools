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
#     },
#     {
#     "timestamp": "2026-12-29T07:15:00",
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
"""Tests for the broker tool implementations."""

from __future__ import annotations

import urllib.request
import uuid

import pytest

from calycopis_openapi_client.models import (
    IvoaAbstractUpdate,
    IvoaExecutionRequest,
    IvoaSimpleExecutionSessionPhase,
    IvoaSimpleSessionConnector,
)
from conftest import SESSION_UUID, USERNAME, make_session
from calycopis_broker_tools.tools import (
    DEFAULT_TERMINAL_PHASES,
    STDOUT_CONNECTOR_KIND,
    BrokerTools,
    _SafeRedirectHandler,
)

COMPUTE_KIND = (
    "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/"
    "kinds/compute/simple-compute-resource.yaml"
)
REQUEST_BODY = {
    "compute": {
        "kind": COMPUTE_KIND,
        "meta": {"name": "test-compute"},
        "cores": {"min": 1, "max": 1},
    }
}
UPDATE_BODY = {
    "kind": "uri:enum-value-update",
    "path": "/phase",
    "value": "ACCEPTED",
}


def test_submit_execution_builds_generated_model(tools: BrokerTools, fake_client) -> None:
    result = tools.submit_execution(REQUEST_BODY)
    assert result["result"] == "YES"
    assert result["meta"]["uuid"] == "22222222-2222-4222-8222-222222222222"
    request, follow_redirect = fake_client.submit_calls[0]
    assert isinstance(request, IvoaExecutionRequest)
    assert request.compute is not None
    assert request.compute.kind == COMPUTE_KIND
    assert follow_redirect is True


def test_direct_execution_builds_generated_model(tools: BrokerTools, fake_client) -> None:
    result = tools.direct_execute(REQUEST_BODY)
    assert result["kind"].endswith("scheduled-execution-session.yaml")
    request = fake_client.direct_calls[0]
    assert isinstance(request, IvoaExecutionRequest)
    assert request.compute is not None


def test_get_offer_set(tools: BrokerTools, fake_client) -> None:
    result = tools.get_offer_set(uuid.UUID("22222222-2222-4222-8222-222222222222"))
    assert result["result"] == "YES"
    assert fake_client.offer_set_calls[0] == uuid.UUID(
        "22222222-2222-4222-8222-222222222222"
    )


def test_get_session(tools: BrokerTools, fake_client) -> None:
    result = tools.get_session(SESSION_UUID)
    assert result["meta"]["uuid"] == str(SESSION_UUID)
    assert fake_client.get_session_calls == [SESSION_UUID]


def test_update_session_dispatches_concrete_update(tools: BrokerTools, fake_client) -> None:
    tools.update_session(SESSION_UUID, UPDATE_BODY)
    called_uuid, update = fake_client.update_calls[0]
    assert called_uuid == SESSION_UUID
    assert isinstance(update, IvoaAbstractUpdate)
    assert update.kind == "uri:enum-value-update"


def test_set_session_phase(tools: BrokerTools, fake_client) -> None:
    tools.set_session_phase(SESSION_UUID, "ACCEPTED")
    called_uuid, phase = fake_client.phase_calls[0]
    assert called_uuid == SESSION_UUID
    assert phase is IvoaSimpleExecutionSessionPhase.ACCEPTED


def test_set_session_phase_rejects_unknown_phase(tools: BrokerTools) -> None:
    with pytest.raises(ValueError, match="Unknown session phase"):
        tools.set_session_phase(SESSION_UUID, "NOT_A_PHASE")


def test_wait_for_session_defaults_to_terminal_phases(
    tools: BrokerTools,
    fake_client,
) -> None:
    tools.wait_for_session(SESSION_UUID)
    called_uuid, phases, timeout, interval = fake_client.wait_calls[0]
    assert called_uuid == SESSION_UUID
    assert phases == DEFAULT_TERMINAL_PHASES
    assert timeout == 300.0
    assert interval == 2.0


def test_wait_for_session_accepts_target_phases(tools: BrokerTools, fake_client) -> None:
    tools.wait_for_session(
        SESSION_UUID,
        ["ACCEPTED", "REJECTED"],
        timeout_seconds=5,
        interval_seconds=0.5,
    )
    _, phases, timeout, interval = fake_client.wait_calls[0]
    assert phases == (
        IvoaSimpleExecutionSessionPhase.ACCEPTED,
        IvoaSimpleExecutionSessionPhase.REJECTED,
    )
    assert timeout == 5
    assert interval == 0.5


def test_wait_for_session_validates_timeout(tools: BrokerTools) -> None:
    with pytest.raises(ValueError, match="timeout_seconds"):
        tools.wait_for_session(SESSION_UUID, timeout_seconds=0)


def test_wait_for_session_validates_interval(tools: BrokerTools) -> None:
    with pytest.raises(ValueError, match="interval_seconds"):
        tools.wait_for_session(SESSION_UUID, interval_seconds=-1)


def test_read_connector_without_connector(tools: BrokerTools, fake_client) -> None:
    result = tools.read_connector(SESSION_UUID, "stdout")
    assert result["available"] is False
    assert result["content"] is None
    assert fake_client.get_session_calls == [SESSION_UUID]


def test_read_connector_rejects_unknown_stream(tools: BrokerTools) -> None:
    with pytest.raises(ValueError, match="stream"):
        tools.read_connector(SESSION_UUID, "both")


def test_read_connector_rejects_non_positive_limit(tools: BrokerTools) -> None:
    with pytest.raises(ValueError, match="max_bytes"):
        tools.read_connector(SESSION_UUID, "stdout", max_bytes=0)


def test_secret_is_not_in_tool_error(tools: BrokerTools) -> None:
    # A validation failure must remain useful without echoing credentials.
    with pytest.raises(ValueError) as captured:
        tools.update_session(SESSION_UUID, {"kind": "not-a-known-update"})
    assert USERNAME not in str(captured.value)


def test_read_connector_rejects_non_http_location(tools: BrokerTools, fake_client) -> None:
    connector = IvoaSimpleSessionConnector(
        kind=STDOUT_CONNECTOR_KIND,
        status="AVAILABLE",
        protocol="FILE",
        location="file:///etc/passwd",
    )
    fake_client.session = make_session([connector])
    with pytest.raises(ValueError, match="http or https"):
        tools.read_connector(SESSION_UUID, "stdout")


def test_redirect_handler_keeps_auth_only_for_same_origin() -> None:
    request = urllib.request.Request(
        "http://broker.example/connector",
        headers={"Authorization": "Basic abc"},
    )
    handler = _SafeRedirectHandler()
    same = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "http://broker.example/next",
    )
    assert same.get_header("Authorization") == "Basic abc"
    other = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "http://other.example/next",
    )
    assert other.get_header("Authorization") is None
