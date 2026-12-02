from pathlib import Path

import pytest

from validate_agents import main, parse, validate

AGENTS = Path(__file__).resolve().parent.parent / "agents"

GOOD = """---
name: reviewer
description: Read-only reviewer for pull requests. Use it after a change touches three or more files, or when the user asks for a review before merging anything.
tools: Read, Grep, Glob
model: sonnet
---

Body.

## Budget
- At most 5 tool calls.
"""


@pytest.mark.parametrize("path", sorted(AGENTS.glob("*.md")), ids=lambda p: p.name)
def test_shipped_agents_are_valid(path):
    assert validate(path) == []


def test_main_on_shipped_agents(capsys):
    assert main(["validate", str(AGENTS)]) == 0
    assert "0 errors" in capsys.readouterr().out


def write(tmp_path, name, text):
    path = tmp_path / f"{name}.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_good_agent(tmp_path):
    assert validate(write(tmp_path, "reviewer", GOOD)) == []


@pytest.mark.parametrize("change,message", [
    (("model: sonnet", "model: gpt-4"), "unknown model"),
    (("tools: Read, Grep, Glob", "tools: Read, Write"), "says read-only"),
    (("tools: Read, Grep, Glob", "tools: Read, Teleport"), "unknown tools"),
    (("name: reviewer", "name: Reviewer_Bot"), "kebab-case"),
    (("## Budget", "## Notes"), "Budget"),
    (("description: Read-only reviewer for pull requests. Use it after a change touches three or "
      "more files, or when the user asks for a review before merging anything.",
      "description: Reviews code."), "too short"),
])
def test_broken_agents(tmp_path, change, message):
    path = write(tmp_path, "reviewer", GOOD.replace(*change))
    assert any(message in e for e in validate(path))


def test_mcp_tools_are_accepted(tmp_path):
    text = GOOD.replace("tools: Read, Grep, Glob", "tools: Read, mcp__tickets__get_issue")
    assert validate(write(tmp_path, "reviewer", text)) == []


@pytest.mark.parametrize("text,message", [
    ("no front matter", "missing front matter"),
    ("---\nname: x\n", "not closed"),
    ("---\njust words\n---\n", "without a colon"),
])
def test_parse_errors(text, message):
    with pytest.raises(ValueError, match=message):
        parse(text)


def test_empty_folder(tmp_path, capsys):
    assert main(["validate", str(tmp_path)]) == 1
