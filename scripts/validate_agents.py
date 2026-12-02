"""Validate sub-agent definitions (Markdown with a front-matter block).

Checks, for every agents/*.md:
- front matter has name, description, tools and model;
- name is kebab-case and matches the file name;
- the description is long enough to tell the main agent *when* to use it;
- model is one of haiku, sonnet, opus or inherit;
- tools are known built-ins or MCP tools (mcp__...);
- an agent that says it is read-only has no tool that can write;
- the body sets a budget section, so the agent knows when to stop.

Usage: python scripts/validate_agents.py [agents_dir]   (exit code 1 on errors)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MODELS = {"haiku", "sonnet", "opus", "inherit"}
KNOWN_TOOLS = {"Read", "Write", "Edit", "Grep", "Glob", "Bash", "PowerShell", "WebSearch",
               "WebFetch", "NotebookEdit", "Skill", "Agent"}
WRITE_TOOLS = {"Write", "Edit", "NotebookEdit"}
NAME = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
MIN_DESCRIPTION = 120


def parse(text: str) -> tuple[dict[str, str], str]:
    """Split a simple `key: value` front matter from the body."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing front matter (first line must be ---)")
    try:
        end = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("front matter is not closed with ---") from exc
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"front matter line without a colon: {line!r}")
        meta[key.strip()] = value.strip()
    return meta, "\n".join(lines[end + 1:])


def validate(path: Path) -> list[str]:
    try:
        meta, body = parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return [f"{path.name}: {exc}"]

    errors = [f"{path.name}: missing '{key}'" for key in ("name", "description", "tools", "model")
              if not meta.get(key)]
    name, description = meta.get("name", ""), meta.get("description", "")
    tools = {t.strip() for t in meta.get("tools", "").split(",") if t.strip()}

    if name and (not NAME.match(name) or name != path.stem):
        errors.append(f"{path.name}: name '{name}' must be kebab-case and match the file name")
    if description and len(description) < MIN_DESCRIPTION:
        errors.append(f"{path.name}: description too short to say when to use the agent")
    if meta.get("model") and meta["model"] not in MODELS:
        errors.append(f"{path.name}: unknown model '{meta['model']}'")
    unknown = sorted(t for t in tools if t not in KNOWN_TOOLS and not t.startswith("mcp__"))
    if unknown:
        errors.append(f"{path.name}: unknown tools {unknown}")
    if re.search(r"(?i)\bread-only\b", description) and tools & WRITE_TOOLS:
        errors.append(f"{path.name}: says read-only but has {sorted(tools & WRITE_TOOLS)}")
    if not re.search(r"(?im)^##\s+Budget\b", body):
        errors.append(f"{path.name}: no '## Budget' section")
    return errors


def main(argv: list[str]) -> int:
    folder = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "agents"
    files = sorted(folder.glob("*.md"))
    if not files:
        print(f"No agent files in {folder}")
        return 1
    errors = [e for f in files for e in validate(f)]
    for error in errors:
        print(f"ERROR {error}")
    print(f"{len(files)} agents checked, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
