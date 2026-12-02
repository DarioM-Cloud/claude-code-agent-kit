"""Small context reminders, attached to two hook events.

  UserPromptSubmit: a one-line routing rule on every message (cheap: about 20 tokens).
  PostToolUse:      after a write to an external system, a reminder to verify the real state,
                    because connectors can answer "OK" without applying the change.

Settings (optional environment variables):
  ROUTING_REMINDER   replaces the default one-line routing rule
"""

from __future__ import annotations

import json
import os
import sys

DEFAULT_ROUTING = ("Delegate by weight only when it pays for the agent's start-up cost; "
                   "the token budget wins.")
VERIFY = ("You just wrote to an external system. Connectors can report success without applying "
          "the change: run the verifier agent (real state, version, permissions) before saying "
          "it is done.")


def answer_for(payload: dict, env: dict) -> dict | None:
    event = payload.get("hook_event_name")
    if event == "UserPromptSubmit":
        text = env.get("ROUTING_REMINDER", DEFAULT_ROUTING)
    elif event == "PostToolUse":
        text = VERIFY
    else:
        return None
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    answer = answer_for(payload, dict(os.environ))
    if answer:
        print(json.dumps(answer, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
