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
"""Operations exposed by the broker MCP server."""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Iterable, Literal, Mapping
from urllib.parse import urljoin, urlsplit
from uuid import UUID

from calycopis_openapi_client.models import (
    IvoaAbstractUpdate,
    IvoaExecutionRequest,
    IvoaSimpleExecutionSessionPhase,
)

from .client import BrokerClientFactory, make_client
from .config import ServerConfig

STDOUT_CONNECTOR_KIND = (
    "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/"
    "kinds/executable/docker-container-stdout-get.yaml"
)
STDERR_CONNECTOR_KIND = (
    "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/"
    "kinds/executable/docker-container-stderr-get.yaml"
)
DEFAULT_TERMINAL_PHASES = (
    IvoaSimpleExecutionSessionPhase.COMPLETED,
    IvoaSimpleExecutionSessionPhase.FAILED,
    IvoaSimpleExecutionSessionPhase.CANCELLED,
    IvoaSimpleExecutionSessionPhase.EXPIRED,
    IvoaSimpleExecutionSessionPhase.REJECTED,
)
CONNECTOR_TIMEOUT_SECONDS = 30.0


def _model_to_dict(model: Any) -> dict[str, Any]:
    """Return a JSON-serialisable dictionary for a generated model."""
    if hasattr(model, "to_json"):
        decoded = json.loads(model.to_json())
        if isinstance(decoded, dict):
            return decoded
    if hasattr(model, "to_dict"):
        decoded = model.to_dict()
        if isinstance(decoded, dict):
            return decoded
    raise TypeError(f"Object of type {type(model).__name__} is not JSON-serialisable")


def _phase(value: str | IvoaSimpleExecutionSessionPhase) -> IvoaSimpleExecutionSessionPhase:
    if isinstance(value, IvoaSimpleExecutionSessionPhase):
        return value
    try:
        return IvoaSimpleExecutionSessionPhase(value)
    except ValueError as error:
        raise ValueError(f"Unknown session phase: {value}") from error


def _same_origin(first: str, second: str) -> bool:
    left = urlsplit(first)
    right = urlsplit(second)
    return left.scheme == right.scheme and left.netloc == right.netloc


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow HTTP redirects without forwarding credentials across origins."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is None:
            return None
        target = urlsplit(redirected.full_url)
        if target.scheme not in {"http", "https"} or not target.netloc:
            raise ValueError("connector redirect must be an http or https URL")
        if not _same_origin(req.full_url, redirected.full_url):
            redirected.remove_header("Authorization")
        return redirected


class BrokerTools:
    """Implementation of the MCP tools for one broker."""

    def __init__(
        self,
        config: ServerConfig,
        client_factory: BrokerClientFactory = make_client,
    ) -> None:
        self.config = config
        self._client_factory = client_factory

    def _client(self):
        return self._client_factory(self.config)

    def submit_execution(self, request: Mapping[str, Any]) -> dict[str, Any]:
        model = IvoaExecutionRequest.from_dict(dict(request))
        client = self._client()
        result = client.submit_execution(model, follow_redirect=True)
        return _model_to_dict(result)

    def direct_execute(self, request: Mapping[str, Any]) -> dict[str, Any]:
        model = IvoaExecutionRequest.from_dict(dict(request))
        client = self._client()
        result = client.direct_execute(model)
        return _model_to_dict(result)

    def get_offer_set(self, offer_set_uuid: UUID) -> dict[str, Any]:
        client = self._client()
        result = client.default_api.offer_set_select(offer_set_uuid)
        return _model_to_dict(result)

    def get_session(self, session_uuid: UUID) -> dict[str, Any]:
        client = self._client()
        result = client.get_session(session_uuid)
        return _model_to_dict(result)

    def update_session(
        self,
        session_uuid: UUID,
        update: Mapping[str, Any],
    ) -> dict[str, Any]:
        model = IvoaAbstractUpdate.from_dict(dict(update))
        client = self._client()
        result = client.default_api.session_update(session_uuid, model)
        return _model_to_dict(result)

    def set_session_phase(
        self,
        session_uuid: UUID,
        phase: str | IvoaSimpleExecutionSessionPhase,
    ) -> dict[str, Any]:
        target = _phase(phase)
        client = self._client()
        result = client.set_session_phase(session_uuid, target)
        return _model_to_dict(result)

    def wait_for_session(
        self,
        session_uuid: UUID,
        target_phases: Iterable[str] | None = None,
        timeout_seconds: float = 300.0,
        interval_seconds: float = 2.0,
    ) -> dict[str, Any]:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")

        targets = DEFAULT_TERMINAL_PHASES
        if target_phases:
            targets = tuple(_phase(value) for value in target_phases)
        client = self._client()
        result = client.wait_for_phase(
            session_uuid,
            targets,
            timeout=timeout_seconds,
            interval=interval_seconds,
        )
        return _model_to_dict(result)

    def read_connector(
        self,
        session_uuid: UUID,
        stream: Literal["stdout", "stderr"],
        max_bytes: int = 1_000_000,
    ) -> dict[str, Any]:
        if stream not in {"stdout", "stderr"}:
            raise ValueError("stream must be 'stdout' or 'stderr'")
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")

        kind = STDOUT_CONNECTOR_KIND if stream == "stdout" else STDERR_CONNECTOR_KIND
        client = self._client()
        session = client.get_session(session_uuid)
        connector = None
        for candidate in getattr(session, "connectors", None) or []:
            if getattr(candidate, "kind", None) == kind:
                connector = candidate
                break

        if connector is None:
            return {
                "stream": stream,
                "available": False,
                "connector_status": None,
                "content": None,
                "truncated": False,
            }

        status = getattr(connector, "status", None)
        if not isinstance(status, str) and status is not None:
            status = getattr(status, "value", str(status))
        location = getattr(connector, "location", None)
        if not location:
            return {
                "stream": stream,
                "available": False,
                "connector_status": status,
                "content": None,
                "truncated": False,
            }

        resolved = urljoin(self.config.broker_url.rstrip("/") + "/", location)
        parsed = urlsplit(resolved)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("connector location must be an http or https URL")
        headers = {"Accept": "text/plain"}
        if _same_origin(resolved, self.config.broker_url):
            headers.update(self.config.auth_headers)

        request = urllib.request.Request(resolved, method="GET", headers=headers)
        opener = urllib.request.build_opener(_SafeRedirectHandler())
        with opener.open(
            request,
            timeout=CONNECTOR_TIMEOUT_SECONDS,
        ) as response:
            data = response.read(max_bytes + 1)

        truncated = len(data) > max_bytes
        if truncated:
            data = data[:max_bytes]
        return {
            "stream": stream,
            "available": True,
            "connector_status": status,
            "content": data.decode("utf-8", errors="replace"),
            "truncated": truncated,
        }
