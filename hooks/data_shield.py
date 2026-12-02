"""PreToolUse hook: block credentials and ask before writing personal data.

Credentials (private keys, JWTs, cloud keys, tokens, "password=...") are denied outright.
E-mail addresses and phone numbers trigger a confirmation prompt. The data is never echoed:
the reason shows it masked.

Settings (optional environment variables):
  DATA_SHIELD_ALLOWLIST  path to a file with allowed e-mails or domains, one per line
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Iterator

ALLOWED_DOMAINS = {"example.org", "example.com", "example.net"}
IGNORED_KEYS = {"file_path", "path", "notebook_path", "url", "page_id", "issue_key", "version"}

EMAIL = re.compile(r"[\w.%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
PHONE = re.compile(r"(?<![\w+])\+\d{1,3}[ \-]?\(?\d{1,4}\)?(?:[ \-]?\d){6,}")
CREDENTIALS = [
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JWT", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("API key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}")),
    ("credential in plain text", re.compile(
        r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|private[_-]?key)\b[\"']?"
        r"\s*[:=]\s*[\"']?"
        r"(?!os\.|\$|\{|getenv|process\.env|<|\[|None\b|null\b|true\b|false\b|\*{3})"
        r"[^\s\"'<>,;)]{8,}")),
]


def strings(value: object, key: str | None = None) -> Iterator[str]:
    """Every string inside the tool input, except paths and identifiers."""
    if key in IGNORED_KEYS:
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from strings(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v, key)


def mask_email(address: str) -> str:
    local, _, domain = address.partition("@")
    parts = domain.split(".")
    return f"{local[:1]}***@{parts[0][:1]}***.{parts[-1]}"


def load_allowlist(path: str | None) -> set[str]:
    if not path:
        return set()
    try:
        with open(path, encoding="utf-8") as handle:
            return {line.strip().lower() for line in handle
                    if line.strip() and not line.startswith("#")}
    except OSError:
        return set()


def scan(tool_input: dict, allowlist: set[str] = frozenset()) -> tuple[list[str], list[str]]:
    """Return (credential types found, personal-data warnings), without the raw values."""
    credentials: set[str] = set()
    emails: set[str] = set()  # distinct raw addresses; masking alone would merge them
    phone = False
    for text in strings(tool_input):
        for name, pattern in CREDENTIALS:
            if pattern.search(text):
                credentials.add(name)
        for match in EMAIL.finditer(text):
            address, domain = match.group(0).lower(), match.group(1).lower()
            if domain not in ALLOWED_DOMAINS and address not in allowlist and domain not in allowlist:
                emails.add(address)
        phone = phone or bool(PHONE.search(text))
    warnings = sorted("e-mail " + mask_email(a) for a in emails)
    if phone:
        warnings.append("possible phone number")
    return sorted(credentials), warnings


def decide(credentials: list[str], warnings: list[str]) -> dict | None:
    """Build the hook answer, or None when the content is clean."""
    if credentials:
        decision = "deny"
        reason = ("Data shield: blocked because the content contains " + ", ".join(credentials)
                  + ". Credentials are never written or published; remove them and try again.")
    elif warnings:
        decision = "ask"
        unique = list(dict.fromkeys(warnings))
        shown = ", ".join(unique[:5]) + (f" and {len(warnings) - 5} more" if len(warnings) > 5 else "")
        reason = f"Data shield: the content contains {shown}. Confirm only if it is right to store it."
    else:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                   "permissionDecisionReason": reason}}


def main() -> int:
    payload = json.load(sys.stdin)
    allowlist = load_allowlist(os.environ.get("DATA_SHIELD_ALLOWLIST"))
    answer = decide(*scan(payload.get("tool_input") or {}, allowlist))
    if answer:
        print(json.dumps(answer, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # a hook must never break the session
        print(f"data_shield: internal error ({type(exc).__name__}); content not checked.",
              file=sys.stderr)
        sys.exit(1)
