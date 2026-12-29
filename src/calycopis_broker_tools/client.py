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
#     "timestamp": "2026-12-29T06:52:00",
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
"""Create authenticated clients for the Calycopis ExecutionBroker API."""

from __future__ import annotations

from typing import Protocol

from calycopis_openapi_client import ApiClient, Configuration
from calycopis_openapi_client.wrappers import ExecutionBrokerClient

from .config import ServerConfig


class BrokerClientFactory(Protocol):
    """Callable that builds a client for one request or tool call."""

    def __call__(self, config: ServerConfig) -> ExecutionBrokerClient: ...


def make_client(config: ServerConfig) -> ExecutionBrokerClient:
    """Build a fresh authenticated ExecutionBrokerClient for *config*."""
    configuration = Configuration(
        host=config.broker_url,
        username=config.username,
        password=config.password,
    )
    api_client = ApiClient(configuration)
    for name, value in config.auth_headers.items():
        api_client.default_headers[name] = value
    return ExecutionBrokerClient(host=config.broker_url, api_client=api_client)
