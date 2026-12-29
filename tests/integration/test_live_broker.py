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
#     "timestamp": "2026-12-29T07:02:00",
#     "name": "@deepseek-ai/dsh",
#     "version": "0.2.2-rc.5",
#     "model": "deepseek-flash",
#     "contribution": {
#       "value": 100,
#       "units": "%"
#       }
#     }
#   ]
#
"""Opt-in integration check against a running Calycopis broker."""

from __future__ import annotations

import os
from uuid import UUID

import pytest

from calycopis_broker_tools.config import ConfigError, ServerConfig
from calycopis_broker_tools.tools import BrokerTools

pytestmark = pytest.mark.integration

IMAGE = "ghcr.io/zarquan/heliophorus-cantliei:sha-831ee57"
DIGEST = "sha256:6e495692cc6f1cae2023f261f433d4691aa70b19416730f8301e45fbb74bc526"
DOCKER_KIND = (
    "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/"
    "kinds/executable/docker-container.yaml"
)
REQUEST = {
    "executable": {
        "kind": DOCKER_KIND,
        "meta": {"name": "broker-tools-integration"},
        "image": {
            "locations": [IMAGE],
            "digest": DIGEST,
        },
        "command": ["5", "0"],
    }
}


def _live_tools() -> BrokerTools:
    if os.environ.get("CALYCOPIS_BROKER_INTEGRATION") != "1":
        pytest.skip("set CALYCOPIS_BROKER_INTEGRATION=1 to run the live broker test")
    try:
        config = ServerConfig.from_env()
    except ConfigError as error:
        pytest.skip(f"live broker configuration is unavailable: {error}")
    return BrokerTools(config)


@pytest.fixture
def live_offer():
    tools = _live_tools()
    offer_set = tools.submit_execution(REQUEST)
    assert offer_set["result"] == "YES"
    offers = offer_set.get("offers") or []
    assert offers, "the broker returned no offers"
    offer_uuid = UUID(offers[0]["meta"]["uuid"])
    accepted = tools.set_session_phase(offer_uuid, "ACCEPTED")
    assert accepted["phase"] == "ACCEPTED"
    session = tools.wait_for_session(
        offer_uuid,
        timeout_seconds=180,
        interval_seconds=2,
    )
    return tools, offer_uuid, session


def test_offer_workflow_reaches_a_terminal_phase(live_offer) -> None:
    _, _, session = live_offer
    assert session["phase"] in {
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "EXPIRED",
        "REJECTED",
    }
    assert session["meta"]["uuid"]


def test_connector_output_is_available_when_expected(live_offer) -> None:
    if os.environ.get("CALYCOPIS_BROKER_EXPECT_CONNECTORS") != "1":
        pytest.skip("set CALYCOPIS_BROKER_EXPECT_CONNECTORS=1 for a Docker-profile broker")
    tools, offer_uuid, _ = live_offer
    available = []
    for stream in ("stdout", "stderr"):
        result = tools.read_connector(offer_uuid, stream)
        if result["available"]:
            available.append(result)
    assert available, "the broker exposed no connector output"
    for result in available:
        assert isinstance(result["content"], str)
        assert isinstance(result["truncated"], bool)
