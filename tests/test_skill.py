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
"""Skill consistency tests."""

from __future__ import annotations

import re
from pathlib import Path

from calycopis_broker_tools.server import TOOL_NAMES


def _skill_text() -> str:
    root = Path(__file__).resolve().parents[1]
    skill = (root / "agents" / "skills" / "calycopis-broker" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    reference = (
        root / "agents" / "skills" / "calycopis-broker" / "reference.md"
    ).read_text(encoding="utf-8")
    return skill + "\n" + reference


def test_skill_frontmatter_names_the_broker_skill() -> None:
    root = Path(__file__).resolve().parents[1]
    text = (
        root / "agents" / "skills" / "calycopis-broker" / "SKILL.md"
    ).read_text(encoding="utf-8")
    assert text.startswith("---\n")
    frontmatter = text.split("---\n", 2)[1]
    assert "name: calycopis-broker" in frontmatter
    assert "description:" in frontmatter


def test_every_registered_tool_is_documented() -> None:
    text = _skill_text()
    for name in TOOL_NAMES:
        assert f"`{name}`" in text, f"{name} is not documented in the skill"


def test_skill_mentions_no_unregistered_broker_tools() -> None:
    documented = set(re.findall(r"`(broker_[a-z_]+)`", _skill_text()))
    assert documented <= set(TOOL_NAMES)
