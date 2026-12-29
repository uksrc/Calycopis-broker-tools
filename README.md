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
      "timestamp": "2026-12-29T06:50:00",
      "name": "@deepseek-ai/dsh",
      "version": "0.2.2-rc.5",
      "model": "deepseek-flash",
      "contribution": {
        "value": 100,
        "units": "%"
        }
      },
      {
      "timestamp": "2026-12-29T07:09:00",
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

# Calycopis-broker-tools

A Python MCP server and agent skill for the standard IVOA ExecutionBroker API
exposed by Calycopis-broker.

This project is deliberately a thin client of the standard API. It uses
`calycopis_openapi_client` and does not add broker features. The Calycopis admin
API, multi-broker selection and request builders are separate concerns.

## What it provides

* An MCP server over stdio exposing the five standard API operations.
* Small convenience tools for setting an offer phase, waiting for a session
  phase and reading the standard Docker session connectors.
* A `calycopis-broker` skill that describes the offer, acceptance, monitoring
  and direct-execution workflows and the safety rules.
* A reusable Python layer for configuration, authentication, client creation and
  error mapping.

The server handles one broker per process. Run separate server processes for
separate brokers; it does not compare brokers.

## Installation

Requirements: Python 3.11 or later, `calycopis_openapi_client==1.0.11.dev0` and
a working MCP client. FastMCP is pinned in `pyproject.toml`.

From a clone:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install --extra-index-url https://repo.dev.uksrc.org/repository/localpypi/simple --pre -e '.[dev]'
```

The installed console script starts the server:

```bash
calycopis-broker-tools
```

The wheel is published to the UKSRC Nexus `localpypi` repository by CI. The
package version is `0.1.0.dev0` until the first release.

## Configuration

The server validates its configuration at startup and makes no network request
until a tool is called.

| Variable | Required | Meaning |
|---|---|---|
| `CALYCOPIS_BROKER_URL` | Yes | Broker base URL, for example `http://calycopis-broker:8082`. |
| `CALYCOPIS_BROKER_USERNAME` | Basic auth | Local user name. |
| `CALYCOPIS_BROKER_PASSWORD` or `CALYCOPIS_BROKER_PASSWORD_FILE` | Basic auth | Local user password, or a file containing it. |
| `CALYCOPIS_BROKER_BEARER_TOKEN` or `CALYCOPIS_BROKER_BEARER_TOKEN_FILE` | Bearer auth | Bearer token, or a file containing it. |

Use exactly one authentication mode, and either the direct value or the file
form of a secret. Credentials are never logged or returned by a tool. A
password/token file should be readable only by the server process.

An MCP client registration for a typical client looks like:

```json
{
  "mcpServers": {
    "calycopis-broker": {
      "command": "calycopis-broker-tools",
      "env": {
        "CALYCOPIS_BROKER_URL": "http://calycopis-broker:8082",
        "CALYCOPIS_BROKER_USERNAME": "local-user",
        "CALYCOPIS_BROKER_PASSWORD": "replace-with-the-user-password"
      }
    }
  }
}
```

Do not commit real credentials. For DSH, connect the same command as a stdio
MCP server through a configuration-only MCP bundle and reference secrets from
the loader or mounted files rather than copying them into a profile.

## MCP tools

| Tool | Purpose |
|---|---|
| `broker_submit_execution` | POST an `IvoaExecutionRequest`; follow the offer-set redirect and return the offer set. |
| `broker_direct_execute` | POST a direct execution; follow the redirect and return the session. |
| `broker_get_offer_set` | Read an offer set by UUID. |
| `broker_get_session` | Read a session by UUID. |
| `broker_update_session` | Apply an `IvoaAbstractUpdate` to a session. |
| `broker_set_session_phase` | Convenience wrapper for the standard `/phase` update. |
| `broker_wait_for_session` | Poll until a target or terminal phase, or timeout. |
| `broker_read_connector` | Read the standard Docker stdout/stderr connector text. |

Request and update bodies are JSON objects matching the pinned schema. They are
validated through the generated models' `from_dict()` methods; using the
generated Pydantic base classes directly would lose the concrete discriminator
fields. The skill's reference has examples and links to the schema.

## Skill

The skill is in [`agents/skills/calycopis-broker/`](agents/skills/calycopis-broker/).
Copy that directory into the agent's skills root. For DSH the project-scoped
skill root is `.agents/skills`. The skill is not part of the Python wheel.

The skill requires user confirmation before accepting an offer or starting
direct execution. It tells the agent to report API problem details rather than
retrying writes blindly. The existing demo skill has the same name and should
not be enabled alongside this one.

## Development

```bash
pytest -q
python -m build
```

Unit tests use a local fake broker. The gated integration tests need a running
broker and the same `CALYCOPIS_BROKER_*` configuration variables:

```bash
CALYCOPIS_BROKER_INTEGRATION=1 \
  pytest -q -m integration
```

The integration test submits an offer, accepts it, waits for a terminal phase
and checks the connector response. The broker's mock profile does not publish
connector locations; set `CALYCOPIS_BROKER_EXPECT_CONNECTORS=1` only when the
broker is running with the Docker profile and real connector output is
available. CI runs the unit and protocol tests and builds the wheel.

## Future extensions

Request builders are optional future work in this project. Schema-derived
constructors could eventually move into `Calycopis-openapi`. Multi-broker
comparison and selection are intended for a separate project with its own MCP
server and skill.

## Known generated-client issue

The pinned `calycopis_openapi_client==1.0.11.dev0` recurses in
`IvoaSimpleExecutionSession.from_dict()`. The Calycopis broker currently returns
scheduled execution sessions, including for direct execution, so those responses
parse correctly and the broker workflow works. A broker that returns a simple
execution session would fail to parse until the generated client is fixed; this
project does not work around the generated client.

## Licence

GPL-3.0-or-later. See [LICENSE](LICENSE). Contributions are accepted under the
Developer Certificate of Origin; see [CONTRIBUTING.md](CONTRIBUTING.md).
