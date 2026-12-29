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
#     },
#     {
#     "timestamp": "2026-12-29T07:09:00",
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
"""Configuration tests."""

from __future__ import annotations

import base64
import json

import pytest

from calycopis_broker_tools.config import ConfigError, ServerConfig


def test_basic_authentication_from_environment() -> None:
    config = ServerConfig.from_env(
        {
            "CALYCOPIS_BROKER_URL": " http://broker.example/ ",
            "CALYCOPIS_BROKER_USERNAME": "alice",
            "CALYCOPIS_BROKER_PASSWORD": "secret",
        }
    )
    assert config.broker_url == "http://broker.example"
    token = base64.b64encode(b"alice:secret").decode("ascii")
    assert config.auth_headers == {"Authorization": f"Basic {token}"}


def test_basic_authentication_from_password_file(tmp_path) -> None:
    password_file = tmp_path / "password"
    password_file.write_text("secret\n", encoding="utf-8")
    config = ServerConfig.from_env(
        {
            "CALYCOPIS_BROKER_URL": "https://broker.example",
            "CALYCOPIS_BROKER_USERNAME": "alice",
            "CALYCOPIS_BROKER_PASSWORD_FILE": str(password_file),
        }
    )
    assert config.password == "secret"


def test_bearer_authentication_from_token_file(tmp_path) -> None:
    token_file = tmp_path / "token"
    token_file.write_text("token-value\n", encoding="utf-8")
    config = ServerConfig.from_env(
        {
            "CALYCOPIS_BROKER_URL": "http://broker.example",
            "CALYCOPIS_BROKER_BEARER_TOKEN_FILE": str(token_file),
        }
    )
    assert config.auth_headers == {"Authorization": "Bearer token-value"}


def test_direct_and_file_password_conflict(tmp_path) -> None:
    password_file = tmp_path / "password"
    password_file.write_text("file-secret", encoding="utf-8")
    with pytest.raises(ConfigError) as captured:
        ServerConfig.from_env(
            {
                "CALYCOPIS_BROKER_URL": "http://broker.example",
                "CALYCOPIS_BROKER_USERNAME": "alice",
                "CALYCOPIS_BROKER_PASSWORD": "direct-secret",
                "CALYCOPIS_BROKER_PASSWORD_FILE": str(password_file),
            }
        )
    assert "direct-secret" not in str(captured.value)


def test_basic_and_bearer_conflict() -> None:
    with pytest.raises(ConfigError) as captured:
        ServerConfig.from_env(
            {
                "CALYCOPIS_BROKER_URL": "http://broker.example",
                "CALYCOPIS_BROKER_USERNAME": "alice",
                "CALYCOPIS_BROKER_PASSWORD": "secret",
                "CALYCOPIS_BROKER_BEARER_TOKEN": "token",
            }
        )
    assert "not both" in str(captured.value)


def test_missing_url() -> None:
    with pytest.raises(ConfigError, match="CALYCOPIS_BROKER_URL"):
        ServerConfig.from_env({})


def test_invalid_url() -> None:
    with pytest.raises(ConfigError, match="http or https"):
        ServerConfig.from_env(
            {
                "CALYCOPIS_BROKER_URL": "broker.example",
                "CALYCOPIS_BROKER_USERNAME": "alice",
                "CALYCOPIS_BROKER_PASSWORD": "secret",
            }
        )


def test_password_without_username() -> None:
    with pytest.raises(ConfigError, match="must be set together"):
        ServerConfig.from_env(
            {
                "CALYCOPIS_BROKER_URL": "http://broker.example",
                "CALYCOPIS_BROKER_PASSWORD": "secret",
            }
        )


def test_missing_authentication() -> None:
    with pytest.raises(ConfigError, match="set CALYCOPIS_BROKER_USERNAME"):
        ServerConfig.from_env(
            {
                "CALYCOPIS_BROKER_URL": "http://broker.example",
            }
        )


def test_missing_secret_file_is_reported_without_secret(tmp_path) -> None:
    with pytest.raises(ConfigError, match="could not be read") as captured:
        ServerConfig.from_env(
            {
                "CALYCOPIS_BROKER_URL": "http://broker.example",
                "CALYCOPIS_BROKER_USERNAME": "alice",
                "CALYCOPIS_BROKER_PASSWORD_FILE": str(tmp_path / "missing"),
            }
        )
    assert "alice" not in str(captured.value)


def test_config_is_json_serialisable() -> None:
    config = ServerConfig(
        broker_url="http://broker.example",
        username="alice",
        password="secret",
    )
    assert json.loads(json.dumps(config.auth_headers)) == config.auth_headers
