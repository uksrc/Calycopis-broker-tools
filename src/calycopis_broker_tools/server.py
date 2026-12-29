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
"""FastMCP server registration for the broker tools."""

from __future__ import annotations

from typing import Any, Callable, Literal
from uuid import UUID

from fastmcp import FastMCP

from .client import BrokerClientFactory, make_client
from .config import ServerConfig
from .errors import to_tool_error
from .tools import BrokerTools
from .version import __version__

READ_ONLY = {"readOnlyHint": True}
WRITE = {"readOnlyHint": False}
TOOL_NAMES = (
    "broker_submit_execution",
    "broker_direct_execute",
    "broker_get_offer_set",
    "broker_get_session",
    "broker_update_session",
    "broker_set_session_phase",
    "broker_wait_for_session",
    "broker_read_connector",
)
SERVER_INSTRUCTIONS = (
    "Tools for one Calycopis ExecutionBroker. Request and update bodies are JSON "
    "objects matching the pinned Calycopis-openapi schema. Use the "
    "calycopis-broker skill. Confirm with the user before accepting an offer or "
    "starting a direct execution."
)


def _invoke(call: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return call()
    except Exception as error:
        raise to_tool_error(error) from None


def build_server(
    tools: BrokerTools,
    version: str = __version__,
) -> FastMCP:
    """Build the FastMCP server around an implementation object."""
    mcp = FastMCP(
        name="calycopis-broker",
        instructions=SERVER_INSTRUCTIONS,
        version=version,
        mask_error_details=False,
    )

    @mcp.tool(
        name="broker_submit_execution",
        description=(
            "Submit an IvoaExecutionRequest JSON object. Follows the offer-set "
            "redirect and returns the IvoaOfferSetResponse."
        ),
        annotations=WRITE,
    )
    def broker_submit_execution(request: dict[str, Any]) -> dict[str, Any]:
        return _invoke(lambda: tools.submit_execution(request))

    @mcp.tool(
        name="broker_direct_execute",
        description=(
            "Submit a direct IvoaExecutionRequest JSON object. Follows the "
            "redirect and returns the execution session."
        ),
        annotations=WRITE,
    )
    def broker_direct_execute(request: dict[str, Any]) -> dict[str, Any]:
        return _invoke(lambda: tools.direct_execute(request))

    @mcp.tool(
        name="broker_get_offer_set",
        description="Read an IvoaOfferSetResponse by its UUID.",
        annotations=READ_ONLY,
    )
    def broker_get_offer_set(offer_set_uuid: UUID) -> dict[str, Any]:
        return _invoke(lambda: tools.get_offer_set(offer_set_uuid))

    @mcp.tool(
        name="broker_get_session",
        description="Read an execution session by its UUID.",
        annotations=READ_ONLY,
    )
    def broker_get_session(session_uuid: UUID) -> dict[str, Any]:
        return _invoke(lambda: tools.get_session(session_uuid))

    @mcp.tool(
        name="broker_update_session",
        description=(
            "Apply an IvoaAbstractUpdate JSON object to a session. Use the "
            "schema kinds; for phase changes the phase helper is simpler."
        ),
        annotations=WRITE,
    )
    def broker_update_session(
        session_uuid: UUID,
        update: dict[str, Any],
    ) -> dict[str, Any]:
        return _invoke(lambda: tools.update_session(session_uuid, update))

    @mcp.tool(
        name="broker_set_session_phase",
        description=(
            "Set a session phase through the standard /phase update. For "
            "example ACCEPTED or REJECTED; the broker validates the transition."
        ),
        annotations=WRITE,
    )
    def broker_set_session_phase(
        session_uuid: UUID,
        phase: str,
    ) -> dict[str, Any]:
        return _invoke(lambda: tools.set_session_phase(session_uuid, phase))

    @mcp.tool(
        name="broker_wait_for_session",
        description=(
            "Poll a session until one of the target phases is reached, or a "
            "timeout expires. If no target is supplied, waits for COMPLETED, "
            "FAILED, CANCELLED, EXPIRED or REJECTED."
        ),
        annotations=READ_ONLY,
    )
    def broker_wait_for_session(
        session_uuid: UUID,
        target_phases: list[str] | None = None,
        timeout_seconds: float = 300.0,
        interval_seconds: float = 2.0,
    ) -> dict[str, Any]:
        return _invoke(
            lambda: tools.wait_for_session(
                session_uuid,
                target_phases,
                timeout_seconds,
                interval_seconds,
            )
        )

    @mcp.tool(
        name="broker_read_connector",
        description=(
            "Read stdout or stderr from the standard Docker session connector. "
            "Returns available=false with the connector status when no output "
            "location is ready yet. The content is bounded by max_bytes."
        ),
        annotations=READ_ONLY,
    )
    def broker_read_connector(
        session_uuid: UUID,
        stream: Literal["stdout", "stderr"],
        max_bytes: int = 1_000_000,
    ) -> dict[str, Any]:
        return _invoke(
            lambda: tools.read_connector(
                session_uuid,
                stream,
                max_bytes,
            )
        )

    return mcp


def create_server(
    config: ServerConfig | None = None,
    client_factory: BrokerClientFactory | None = None,
) -> FastMCP:
    """Create the server, loading configuration from the environment by default."""
    if config is None:
        config = ServerConfig.from_env()
    if client_factory is None:
        client_factory = make_client
    return build_server(BrokerTools(config, client_factory))
