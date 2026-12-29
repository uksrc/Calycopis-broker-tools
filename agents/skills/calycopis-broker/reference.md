<!--
  <meta:header>
    <meta:licence>
      Copyright (c) 2026, University of Manchester (http://www.manchester.ac.uk/)

      This information is free software: you can redistribute it and/or modify
      it under the terms of the GNU General Public License as published by
      the Free Software Foundation, either version 3 of the License, or
      (at your option) any later version.

      This information is distributed in the hope that it will be useful,
      but WITHOUT ANY WARRANTY; without even the implied warranty of
      MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
      GNU General Public License for more details.

      You should have received a copy of the GNU General Public License
      along with this program.  If not, see <http://www.gnu.org/licenses/>.
    </meta:licence>
  </meta:header>

  AIMetrics: [
      {
      "timestamp": "2026-12-29T06:54:00",
      "name": "@deepseek-ai/dsh",
      "version": "0.2.2-rc.5",
      "model": "deepseek-flash",
      "contribution": {
        "value": 100,
        "units": "%"
        }
      },
      {
      "timestamp": "2026-12-29T07:15:00",
      "name": "@deepseek-ai/dsh",
      "version": "0.2.2-rc.5",
      "model": "deepseek-flash",
      "contribution": {
        "value": 5,
        "units": "%"
        }
      }
    ]
-->

# Calycopis broker tools reference

## Server configuration

| Variable | Meaning |
|---|---|
| `CALYCOPIS_BROKER_URL` | Broker base URL, required. |
| `CALYCOPIS_BROKER_USERNAME` | Local user name for Basic authentication. |
| `CALYCOPIS_BROKER_PASSWORD` or `CALYCOPIS_BROKER_PASSWORD_FILE` | Password for Basic authentication. |
| `CALYCOPIS_BROKER_BEARER_TOKEN` or `CALYCOPIS_BROKER_BEARER_TOKEN_FILE` | Alternative bearer authentication. |

Use one authentication mode and one value/file form of each secret. The server
validates its configuration at startup and does not connect until a tool is
called. It runs one broker per process over stdio.

## Tool contract

| Tool | Request |
|---|---|
| `broker_submit_execution` | `request`: an `IvoaExecutionRequest` JSON object. |
| `broker_direct_execute` | `request`: an `IvoaExecutionRequest` JSON object. |
| `broker_get_offer_set` | `offer_set_uuid`: UUID string. |
| `broker_get_session` | `session_uuid`: UUID string. |
| `broker_update_session` | `session_uuid`, `update`: `IvoaAbstractUpdate` JSON object. |
| `broker_set_session_phase` | `session_uuid`, `phase`: phase string. |
| `broker_wait_for_session` | `session_uuid`, optional `target_phases`, `timeout_seconds`, `interval_seconds`. |
| `broker_read_connector` | `session_uuid`, `stream` (`stdout` or `stderr`), optional `max_bytes`. |

`broker_submit_execution` follows the standard offer-set redirect and returns the
offer set. `broker_direct_execute` follows its session redirect and returns the
session. `broker_set_session_phase` uses the standard `IvoaEnumValueUpdate` for
the `/phase` path. `broker_wait_for_session` defaults to the terminal phases
`COMPLETED`, `FAILED`, `CANCELLED`, `EXPIRED` and `REJECTED`.

## Example Docker request

Replace the image digest with one known to the target broker if its digest check
requires it.

```json
{
  "executable": {
    "kind": "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/kinds/executable/docker-container.yaml",
    "meta": {"name": "example"},
    "image": {
      "locations": ["ghcr.io/zarquan/heliophorus-cantliei:sha-831ee57"],
      "digest": "sha256:6e495692cc6f1cae2023f261f433d4691aa70b19416730f8301e45fbb74bc526"
    },
    "command": ["1", "0"]
  },
  "compute": {
    "kind": "https://www.purl.org/ivoa.net/Calycopis-openapi/schema/v1.0/kinds/compute/simple-compute-resource.yaml",
    "meta": {"name": "compute"},
    "cores": {"min": 1, "max": 1},
    "memory": {"min": 1, "max": 1}
  }
}
```

The request body is JSON, not a generated Pydantic object. The server uses the
generated `from_dict()` dispatchers so concrete `kind` variants, including
executables and updates, are preserved. The full schema is
[execution-broker.yaml](https://github.com/uksrc/Calycopis-openapi/blob/main/schema/v1.0/execution-broker.yaml).

## Phase updates

```json
{
  "kind": "uri:enum-value-update",
  "path": "/phase",
  "value": "ACCEPTED"
}
```

Use `broker_set_session_phase` for this common case. The broker validates the
transition; `REJECTED` and `EXPIRED` are offer outcomes, not successful
executions. Use `broker_get_session` to inspect the result.

## Session connectors

A session may advertise standard Docker stdout and stderr connectors with HTTP
locations. `broker_read_connector` finds them by kind, resolves a relative
location against the broker URL and returns:

```json
{
  "stream": "stdout",
  "available": true,
  "connector_status": "AVAILABLE",
  "content": "...",
  "truncated": false
}
```

If no matching connector exists or it has no location yet, `available` is false
and `content` is null. Credentials are only sent when the connector URL has the
same origin as the broker URL; redirects to another origin drop them. Output is
bounded by `max_bytes`.

## Errors

Expected API and validation failures are returned as MCP tool errors whose text
is JSON, for example:

```json
{
  "error": {
    "kind": "api-error",
    "status": 400,
    "type": "urn:ivoa:calycopis:error:example",
    "title": "Bad Request",
    "detail": "...",
    "messages": []
  }
}
```

Other kinds are `configuration-error`, `validation-error`, `timeout`,
`http-error` and `transport-error`. Do not retry a write after an ambiguous
network failure; read the affected offer set or session first.
