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
"""Shared fixtures for the broker-tools tests."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest

from calycopis_broker_tools.config import ServerConfig
from calycopis_broker_tools.tools import BrokerTools
from calycopis_openapi_client.models import (
    IvoaComponentMetadata,
    IvoaOfferSetResponse,
    IvoaScheduledExecutionSession,
    IvoaSimpleExecutionSessionPhase,
)

SESSION_KIND = (
    "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/"
    "kinds/session/scheduled-execution-session.yaml"
)
OFFER_SET_KIND = (
    "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/"
    "kinds/offerset/execution-offerset.yaml"
)
SESSION_UUID = UUID("11111111-1111-4111-8111-111111111111")
OFFER_SET_UUID = UUID("22222222-2222-4222-8222-222222222222")
USERNAME = "alice"
PASSWORD = "correct-horse-battery-staple"


def make_session(connectors: Any = None) -> IvoaScheduledExecutionSession:
    return IvoaScheduledExecutionSession(
        kind=SESSION_KIND,
        meta=IvoaComponentMetadata(uuid=SESSION_UUID, name="test-session"),
        phase=IvoaSimpleExecutionSessionPhase.OFFERED,
        connectors=connectors,
    )


def make_offer_set() -> IvoaOfferSetResponse:
    return IvoaOfferSetResponse(
        kind=OFFER_SET_KIND,
        meta=IvoaComponentMetadata(uuid=OFFER_SET_UUID, name="test-offerset"),
        result="YES",
    )


class FakeDefaultApi:
    def __init__(self, client: "FakeBrokerClient") -> None:
        self.client = client

    def offer_set_select(self, offer_set_uuid: UUID) -> IvoaOfferSetResponse:
        self.client.offer_set_calls.append(offer_set_uuid)
        return self.client.offer_set

    def session_update(self, session_uuid: UUID, update: Any) -> IvoaScheduledExecutionSession:
        self.client.update_calls.append((session_uuid, update))
        return self.client.session


class FakeBrokerClient:
    def __init__(
        self,
        offer_set: IvoaOfferSetResponse | None = None,
        session: IvoaScheduledExecutionSession | None = None,
    ) -> None:
        self.offer_set = offer_set or make_offer_set()
        self.session = session or make_session()
        self.default_api = FakeDefaultApi(self)
        self.submit_calls: list[Any] = []
        self.direct_calls: list[Any] = []
        self.get_session_calls: list[UUID] = []
        self.offer_set_calls: list[UUID] = []
        self.update_calls: list[tuple[UUID, Any]] = []
        self.phase_calls: list[tuple[UUID, Any]] = []
        self.wait_calls: list[tuple[UUID, Any, float, float]] = []

    def submit_execution(self, request: Any, follow_redirect: bool = True) -> IvoaOfferSetResponse:
        self.submit_calls.append((request, follow_redirect))
        return self.offer_set

    def direct_execute(self, request: Any) -> IvoaScheduledExecutionSession:
        self.direct_calls.append(request)
        return self.session

    def get_session(self, session_uuid: UUID) -> IvoaScheduledExecutionSession:
        self.get_session_calls.append(session_uuid)
        return self.session

    def set_session_phase(self, session_uuid: UUID, phase: Any) -> IvoaScheduledExecutionSession:
        self.phase_calls.append((session_uuid, phase))
        return self.session

    def wait_for_phase(
        self,
        session_uuid: UUID,
        target_phases: Any,
        timeout: float = 300.0,
        interval: float = 2.0,
    ) -> IvoaScheduledExecutionSession:
        self.wait_calls.append((session_uuid, tuple(target_phases), timeout, interval))
        return self.session


@pytest.fixture
def config() -> ServerConfig:
    return ServerConfig(
        broker_url="http://broker.example",
        username=USERNAME,
        password=PASSWORD,
    )


@pytest.fixture
def fake_client() -> FakeBrokerClient:
    return FakeBrokerClient()


@pytest.fixture
def tools(config: ServerConfig, fake_client: FakeBrokerClient) -> BrokerTools:
    return BrokerTools(config, lambda ignored: fake_client)
