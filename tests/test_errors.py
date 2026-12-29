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
#     }
#   ]
#
"""Error mapping tests."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError

from calycopis_broker_tools.config import ConfigError
from calycopis_broker_tools.errors import to_tool_error
from calycopis_openapi_client.exceptions import ApiException


def _payload(error: BaseException) -> dict:
    return json.loads(str(to_tool_error(error)))


def test_api_problem_details_are_preserved() -> None:
    body = {
        "type": "urn:ivoa:calycopis:error:example",
        "title": "Bad Request",
        "status": 400,
        "detail": "the request was not accepted",
        "messages": [{"message": "a validation message"}],
    }
    error = ApiException(
        status=400,
        reason="Bad Request",
        body=json.dumps(body),
    )
    payload = _payload(error)
    assert payload["error"]["kind"] == "api-error"
    assert payload["error"]["status"] == 400
    assert payload["error"]["type"] == body["type"]
    assert payload["error"]["messages"] == body["messages"]


def test_api_error_without_problem_body_keeps_status() -> None:
    error = ApiException(status=503, reason="Service Unavailable", body="not-json")
    payload = _payload(error)
    assert payload["error"]["kind"] == "api-error"
    assert payload["error"]["status"] == 503
    assert payload["error"]["detail"] == "Service Unavailable"


def test_configuration_error_is_classified() -> None:
    payload = _payload(ConfigError("missing broker URL"))
    assert payload["error"] == {
        "detail": "missing broker URL",
        "kind": "configuration-error",
    }


def test_validation_error_is_classified() -> None:
    payload = _payload(ValueError("unknown discriminator"))
    assert payload["error"]["kind"] == "validation-error"


def test_timeout_is_classified() -> None:
    payload = _payload(TimeoutError("wait expired"))
    assert payload["error"]["kind"] == "timeout"


def test_http_error_is_classified() -> None:
    error = HTTPError(
        url="http://broker.example/session",
        code=404,
        msg="Not Found",
        hdrs=None,
        fp=None,
    )
    payload = _payload(error)
    assert payload["error"]["kind"] == "http-error"
    assert payload["error"]["status"] == 404


def test_transport_error_is_classified() -> None:
    payload = _payload(URLError("connection refused"))
    assert payload["error"]["kind"] == "transport-error"
    assert "connection refused" in payload["error"]["detail"]
