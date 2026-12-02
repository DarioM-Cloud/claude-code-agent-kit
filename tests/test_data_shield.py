import json
import subprocess
import sys
from pathlib import Path

import pytest

from data_shield import decide, mask_email, scan

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "data_shield.py"

# Secret-shaped values are assembled at run time so the repository never contains one.
FAKE = {
    "GitHub token": "gh" + "p_" + "A1b2C3d4" * 5,
    "AWS access key": "AK" + "IA" + "Q" * 16,
    "API key": "sk" + "-ant-" + "x" * 30,
    "JWT": "ey" + "J" + "a" * 12 + ".ey" + "J" + "b" * 12 + ".sig",
    "private key": "-----BEGIN RSA PRIV" + "ATE KEY-----",
    "credential in plain text": "pass" + "word = " + "hunter2hunter2",
}


@pytest.mark.parametrize("kind,value", FAKE.items())
def test_credentials_are_denied(kind, value):
    credentials, _ = scan({"content": f"config\n{value}\n"})
    assert kind in credentials
    answer = decide(credentials, [])
    assert answer["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert value not in json.dumps(answer)


@pytest.mark.parametrize("text", [
    "password = os.environ['DB_PASSWORD']",
    "api_key: ${API_KEY}",
    "secret = None",
    "token = <your token here>",
])
def test_placeholders_are_not_credentials(text):
    assert scan({"content": text}) == ([], [])


def test_personal_e_mail_asks_and_is_masked():
    credentials, warnings = scan({"new_string": "contact jane.doe@acme-corp.io"})
    assert credentials == []
    assert warnings == ["e-mail j***@a***.io"]
    answer = decide(credentials, warnings)
    assert answer["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert "jane.doe" not in json.dumps(answer)


def test_example_domains_and_allowlist_pass():
    assert scan({"content": "admin@example.org team@example.com"}) == ([], [])
    assert scan({"content": "ops@partner.io"}, {"partner.io"}) == ([], [])


def test_phone_numbers_ask():
    assert "possible phone number" in scan({"content": "call +00 0 0000 0000"})[1]


def test_paths_and_ids_are_ignored():
    assert scan({"file_path": "/home/jane@acme.io/notes.md", "content": "ok"}) == ([], [])


def test_nested_structures_are_scanned():
    credentials, _ = scan({"edits": [{"new_string": FAKE["GitHub token"]}]})
    assert credentials == ["GitHub token"]


def test_clean_content_has_no_answer():
    assert decide(*scan({"content": "def add(a, b):\n    return a + b"})) is None


def test_many_warnings_are_summarised():
    text = " ".join(f"user{i}@corp{i}.io" for i in range(8))
    reason = decide(*scan({"content": text}))["hookSpecificOutput"]["permissionDecisionReason"]
    assert "and 3 more" in reason


def test_mask_email():
    assert mask_email("someone@mail.company.org") == "s***@m***.org"


def test_hook_end_to_end():
    payload = {"tool_name": "Write", "tool_input": {"content": FAKE["AWS access key"]}}
    result = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload),
                            capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    clean = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"tool_input": {}}),
                           capture_output=True, text=True, check=True)
    assert clean.stdout == ""
