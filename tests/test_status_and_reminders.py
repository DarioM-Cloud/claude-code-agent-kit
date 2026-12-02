import datetime as dt

import pytest

from context_reminders import DEFAULT_ROUTING, answer_for
from status_line import context_used, deadline_text, render

TODAY = dt.date(2026, 6, 1)


def test_status_line_with_everything():
    payload = {"model": {"display_name": "Opus"}, "context_window": {"used_percentage": 42.4},
               "workspace": {"current_dir": "/home/me/projects/api/"}}
    env = {"STATUS_DEADLINE": "2026-06-11", "STATUS_DEADLINE_LABEL": "days to release"}
    assert render(payload, env, TODAY) == "Opus | context 42% | 10 days to release | api"


def test_status_line_minimal():
    assert render({}, {}, TODAY) == "Claude"


def test_context_computed_from_token_usage():
    payload = {"context_window": {"context_window_size": 200_000,
                                  "current_usage": {"input_tokens": 50_000,
                                                    "cache_read_input_tokens": 50_000,
                                                    "note": "ignored"}}}
    assert context_used(payload) == "50%"


@pytest.mark.parametrize("deadline,expected", [
    ("2026-06-01", "0 days left"), ("2026-05-01", "deadline passed"), ("soon", None), (None, None),
])
def test_deadline_text(deadline, expected):
    assert deadline_text(deadline, "days left", TODAY) == expected


def test_routing_reminder_default_and_custom():
    answer = answer_for({"hook_event_name": "UserPromptSubmit"}, {})
    assert answer["hookSpecificOutput"]["additionalContext"] == DEFAULT_ROUTING
    custom = answer_for({"hook_event_name": "UserPromptSubmit"}, {"ROUTING_REMINDER": "Be brief."})
    assert custom["hookSpecificOutput"]["additionalContext"] == "Be brief."


def test_verify_reminder_after_external_write():
    answer = answer_for({"hook_event_name": "PostToolUse", "tool_name": "mcp__wiki__update_page"}, {})
    assert "verifier" in answer["hookSpecificOutput"]["additionalContext"]


def test_other_events_are_ignored():
    assert answer_for({"hook_event_name": "Stop"}, {}) is None
