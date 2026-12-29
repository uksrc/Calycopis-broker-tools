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
      }
    ]
-->

# AGENTS.md

Guidance for AI agents working in this repository. Humans should start with
[README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## What this is

`Calycopis-broker-tools` is a Python MCP server and agent skill for the standard
IVOA ExecutionBroker API exposed by `Calycopis-broker`. It uses the generated
`calycopis_openapi_client` package. The Calycopis admin API, multi-broker
comparison and request-building workflows are separate concerns and are not part
of this repository.

## Layout

| Path | What it is |
|---|---|
| `src/calycopis_broker_tools/` | Configuration, client factory, MCP server and tools. |
| `tests/` | Unit, protocol and gated integration tests. |
| `agents/skills/calycopis-broker/` | The `calycopis-broker` skill and its reference. |
| `agents/plans/` | Plan documents for work in this repository. |
| `agents/rules/` | Shared coding rules. |
| `bin/` | Agent commit, setup and GitHub wrappers. |
| `.github/workflows/` | Build, test and package publishing. |

## Development

Use Python 3.11 or later. The generated client dependency is resolved from the
UKSRC Nexus `localpypi` repository; the `pyproject.toml` dependency pins are the
source of truth.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install --extra-index-url https://repo.dev.uksrc.org/repository/localpypi/simple --pre -e '.[dev]'
pytest -q
python -m build
```

The MCP server runs over stdio through the `calycopis-broker-tools` console
script. Do not add a network listener as part of the initial implementation.

## Coding rules

The rules in [`agents/rules/`](agents/rules/) apply to every file an agent
creates or modifies, and to every agent commit message.

| Rule | Requirement |
|---|---|
| [`licence-header.mdc`](agents/rules/licence-header.mdc) | Every new source file starts with the GPL `<meta:header>` block, using the comment syntax for its language and the University of Manchester copyright line. |
| [`copyright-year.mdc`](agents/rules/copyright-year.mdc) | When a file carrying a `<meta:licence>` block is modified, bump its `Copyright` year to the current year. |
| [`ai-metrics.mdc`](agents/rules/ai-metrics.mdc) | One `AIMetrics` entry per change, appended to a file header. Every agent commit message and every GitHub issue, pull request, comment or review ends with an `AIMetrics` block. |
| [`unexpected-behaviour.mdc`](agents/rules/unexpected-behaviour.mdc) | Stop and report unexpected behaviour from the broker service or generated client instead of coding around it. |
| [`plan-documents.mdc`](agents/rules/plan-documents.mdc) | Plans live in `agents/plans/` with a Status section and AIMetrics. |

The `name`, `version` and `model` fields must describe the agent that did the
work. For DSH this is `@deepseek-ai/dsh`, the installed version, and the model
from the active profile. Headers are not required on dotfiles, lockfiles,
machine-generated files or `agents/rules/*.mdc`.

The project's rule copies include University of Manchester copyright wording and
the Calycopis plan conventions. Keep the MCP server and skill contracts aligned
with the pinned `Calycopis-openapi` schema.

## Commit identity and sign-off

Agent commits use the agent as author and the repository's configured user as
committer and DCO signatory.

| Field | Value |
|---|---|
| Author | `DeepSeek Harness <dave.morris+dsh@manchester.ac.uk>`, from `agents/git-identity.env` |
| Committer and sign-off | the repository's `user.name`/`user.email` |

```bash
bin/setup-agent-git          # once per clone
bin/agent-commit -m "Message"
bin/agent-commit -F -        # message on stdin
```

Pass commit arguments through `bin/agent-commit`; `--author` is rejected. The
`Signed-off-by` trailer is appended after the AIMetrics block. Commit only after
the change set and commit message have been approved.

## Repository and GitHub flow

This clone's `origin` is the fork and `uksrc` is the upstream repository.
Feature branches are pushed to the fork and pull requests are opened against
`uksrc/main`. Use `bin/gh` for GitHub operations; it reads a token from a mounted
secret file.

* Default token: `/run/secrets/dsh-github-token-zarquan`.
* Upstream PRs use `GH_SECRET_FILE=/run/secrets/dsh-github-token-uksrc` inline on
  the command. Do not export it; DSH strips credential-shaped environment values.
* Push over HTTPS with a short-lived `GIT_ASKPASS` helper. Never put a token on a
  command line or in `.git/config`.

## Secrets and tools

Credentials for the MCP server come from its environment or mounted secret
files; never commit them or print them in tool output. Tool request bodies are
JSON objects validated through the generated models' `from_dict()` methods.
Read-only tools carry read-only annotations; accepting offers, direct execution
and session updates require explicit user confirmation through the skill.
