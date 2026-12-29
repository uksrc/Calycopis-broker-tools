---
name: calycopis-broker
description: Use when submitting, accepting, monitoring or inspecting work through the IVOA ExecutionBroker API of a Calycopis broker. Requires the calycopis-broker MCP server; ask the user before accepting an offer or starting direct execution.
---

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
      }
    ]
-->

# Calycopis broker

Use the `calycopis-broker` MCP tools to submit work to one IVOA ExecutionBroker
and follow the resulting offer or execution session. The auth scope is the
normal broker API, not the Calycopis admin API.

## Before you start

Check that the MCP server is connected and that the user has given you a broker
URL (and, if needed, the identity to use). The server handles one broker. If
there are several brokers, use a separate server process for each one.

A request body is a JSON `IvoaExecutionRequest`. Use the kinds and fields in the
pinned schema and in [reference.md](reference.md); do not invent kind URIs.
Request and update bodies are validated by the server.

## Tools

| Tool | Use |
|---|---|
| `broker_submit_execution` | Submit a request and read the resulting offer set. |
| `broker_direct_execute` | Start an immediate execution and read the session. |
| `broker_get_offer_set` | Read an offer set by UUID. |
| `broker_get_session` | Read a session by UUID. |
| `broker_update_session` | Apply a standard `IvoaAbstractUpdate` to a session. |
| `broker_set_session_phase` | Set a phase through the standard `/phase` update. |
| `broker_wait_for_session` | Poll until a target or terminal phase or a timeout. |
| `broker_read_connector` | Read stdout or stderr from the standard Docker connector. |

## Offer workflow

1. Build an `IvoaExecutionRequest` that matches the user's request. Use
   `broker_submit_execution`.
2. Report the offer-set `result`, any messages, the offer session UUIDs, costs,
   metrics, schedules and expiry. Summarise; do not paste the entire response
   unless the user asks for it.
3. **Ask the user to choose an offer before accepting it.** Do not accept an
   offer solely because it is the first or cheapest one.
4. Apply the decision with `broker_set_session_phase`: `ACCEPTED` or `REJECTED`.
   Use `broker_update_session` only for other standard update commands.
5. Follow the accepted session with `broker_wait_for_session`. When a connector
   is available, read stdout and stderr with `broker_read_connector` and report
   what the session produced.
6. If a request or update fails, report the structured error and its messages.
   Do not retry a write blindly; an ambiguous failure may have changed state.

Offers expire. Check the session's `expires` value and tell the user if a
decision is likely to be too late.

## Direct execution

Use `broker_direct_execute` only when the user explicitly asks for immediate
execution rather than an offer. Confirm the request, then monitor the returned
session and read its connectors when available.

## Safety

* Never send credentials to another service. The server only sends them to the
  broker origin when reading connectors.
* Do not accept an offer, reject an offer or start a direct execution without
  the user's explicit confirmation.
* Do not use this skill for admin operations, pool configuration or multi-broker
  selection. Those are separate tools.
* A Problem Details response is information, not a reason to repeat a write.

See [reference.md](reference.md) for environment variables, request examples,
the standard update shape and connector details.
