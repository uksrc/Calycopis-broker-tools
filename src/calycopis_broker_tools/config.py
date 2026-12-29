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
#     "timestamp": "2026-12-29T06:51:00",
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
"""Configuration for the broker MCP server."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

URL_ENV = "CALYCOPIS_BROKER_URL"
USERNAME_ENV = "CALYCOPIS_BROKER_USERNAME"
PASSWORD_ENV = "CALYCOPIS_BROKER_PASSWORD"
BEARER_TOKEN_ENV = "CALYCOPIS_BROKER_BEARER_TOKEN"


class ConfigError(ValueError):
    """The server configuration is missing or invalid."""


def _read_secret(env: Mapping[str, str], name: str) -> str | None:
    direct = env.get(name)
    filename = env.get(f"{name}_FILE")

    if direct is not None and filename is not None:
        raise ConfigError(
            f"{name} and {name}_FILE are both set; use only one"
        )
    if direct is not None:
        if not direct:
            raise ConfigError(f"{name} must not be empty")
        return direct
    if filename is None:
        return None
    if not filename:
        raise ConfigError(f"{name}_FILE must not be empty")
    try:
        value = Path(filename).read_text(encoding="utf-8").rstrip("\r\n")
    except OSError as error:
        raise ConfigError(f"{name}_FILE could not be read") from error
    if not value:
        raise ConfigError(f"{name}_FILE must not be empty")
    return value


def _required_text(env: Mapping[str, str], name: str) -> str:
    value = env.get(name)
    if value is None or not value.strip():
        raise ConfigError(f"{name} is required")
    return value.strip()


@dataclass(frozen=True)
class ServerConfig:
    """A validated broker connection configuration."""

    broker_url: str
    username: str | None = None
    password: str | None = None
    bearer_token: str | None = None

    def __post_init__(self) -> None:
        parsed = urlsplit(self.broker_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ConfigError("broker URL must be an http or https URL")

        basic = self.username is not None or self.password is not None
        bearer = self.bearer_token is not None
        if basic and bearer:
            raise ConfigError("use either Basic or bearer authentication, not both")
        if basic:
            if self.username is None or self.password is None:
                raise ConfigError(
                    "Basic authentication needs both username and password"
                )
        if not basic and not bearer:
            raise ConfigError("configure Basic or bearer authentication")

    @property
    def auth_headers(self) -> dict[str, str]:
        """Return the authorization header for the configured identity."""
        if self.bearer_token is not None:
            return {"Authorization": f"Bearer {self.bearer_token}"}
        token = base64.b64encode(
            f"{self.username}:{self.password}".encode("utf-8")
        ).decode("ascii")
        return {"Authorization": f"Basic {token}"}

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "ServerConfig":
        """Build a configuration from the process environment."""
        source = os.environ if env is None else env

        broker_url = _required_text(source, URL_ENV).rstrip("/")
        username = source.get(USERNAME_ENV)
        if username is not None and not username:
            raise ConfigError(f"{USERNAME_ENV} must not be empty")

        password = _read_secret(source, PASSWORD_ENV)
        bearer_token = _read_secret(source, BEARER_TOKEN_ENV)

        basic = username is not None or password is not None
        if basic and bearer_token is not None:
            raise ConfigError("use either Basic or bearer authentication, not both")
        if basic and (username is None or password is None):
            raise ConfigError(
                f"{USERNAME_ENV} and {PASSWORD_ENV} must be set together"
            )
        if not basic and bearer_token is None:
            raise ConfigError(
                "set CALYCOPIS_BROKER_USERNAME/CALYCOPIS_BROKER_PASSWORD "
                "or CALYCOPIS_BROKER_BEARER_TOKEN"
            )

        return cls(
            broker_url=broker_url,
            username=username,
            password=password,
            bearer_token=bearer_token,
        )
