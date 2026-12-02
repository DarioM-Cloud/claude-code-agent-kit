"""Status line: model | context used | optional deadline countdown | folder.

Settings (optional environment variables):
  STATUS_DEADLINE        a date (YYYY-MM-DD) to count down to, e.g. a release or a handover
  STATUS_DEADLINE_LABEL  text after the number of days (default "days to deadline")
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys


def context_used(payload: dict) -> str | None:
    window = payload.get("context_window") or {}
    if isinstance(window.get("used_percentage"), (int, float)):
        return f"{window['used_percentage']:.0f}%"
    usage, size = window.get("current_usage") or {}, window.get("context_window_size")
    if isinstance(usage, dict) and size:
        used = sum(v for k, v in usage.items() if k.endswith("tokens") and isinstance(v, (int, float)))
        return f"{100 * used / size:.0f}%"
    return None


def deadline_text(deadline: str | None, label: str, today: dt.date) -> str | None:
    if not deadline:
        return None
    try:
        days = (dt.date.fromisoformat(deadline) - today).days
    except ValueError:
        return None
    return f"{days} {label}" if days >= 0 else "deadline passed"


def render(payload: dict, env: dict, today: dt.date) -> str:
    parts = [(payload.get("model") or {}).get("display_name") or "Claude"]
    context = context_used(payload)
    if context:
        parts.append(f"context {context}")
    countdown = deadline_text(env.get("STATUS_DEADLINE"),
                              env.get("STATUS_DEADLINE_LABEL", "days to deadline"), today)
    if countdown:
        parts.append(countdown)
    folder = (payload.get("workspace") or {}).get("current_dir") or payload.get("cwd")
    if folder:
        parts.append(os.path.basename(folder.rstrip("\\/")))
    return " | ".join(parts)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        payload = {}
    sys.stdout.write(render(payload, dict(os.environ), dt.date.today()))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.stdout.write("Claude")
        sys.exit(0)
