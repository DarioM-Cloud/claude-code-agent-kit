"""PreToolUse hook (Write|Edit): copy a file before it is overwritten.

Copies go to <backup root>/<YYYY-MM-DD>/ with an index file, and are pruned after N days.
The hook never blocks: if anything fails it warns on stderr and lets the edit continue.

Settings (optional environment variables):
  BACKUP_DIR          backup root (default ~/.claude/backups)
  BACKUP_KEEP_DAYS    days to keep copies (default 14)
  BACKUP_MAX_MB       skip files larger than this (default 5)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path


def settings() -> tuple[Path, int, int]:
    root = Path(os.environ.get("BACKUP_DIR", Path.home() / ".claude" / "backups"))
    keep = int(os.environ.get("BACKUP_KEEP_DAYS", "14"))
    max_bytes = int(float(os.environ.get("BACKUP_MAX_MB", "5")) * 1024 * 1024)
    return root, keep, max_bytes


def backup(path: Path, root: Path, max_bytes: int, now: dt.datetime) -> Path | None:
    """Copy `path` into the backup root. Returns the copy, or None when skipped."""
    if not path.is_file() or path.stat().st_size > max_bytes:
        return None
    resolved = path.resolve()
    if root.resolve() in resolved.parents:  # never back up the backups
        return None
    folder = root / now.date().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    fingerprint = hashlib.sha256(str(resolved).encode("utf-8")).hexdigest()[:8]
    target = folder / f"{now:%H%M%S}_{fingerprint}_{path.name}"
    shutil.copy2(path, target)
    with (root / "index.txt").open("a", encoding="utf-8") as index:
        index.write(f"{now:%Y-%m-%d %H:%M:%S} | {resolved} | {target}\n")
    return target


def prune(root: Path, keep_days: int, today: dt.date) -> list[str]:
    """Delete dated folders older than keep_days. Returns the removed folder names."""
    removed = []
    limit = today - dt.timedelta(days=keep_days)
    for child in root.iterdir() if root.is_dir() else []:
        try:
            if child.is_dir() and dt.date.fromisoformat(child.name) < limit:
                shutil.rmtree(child, ignore_errors=True)
                removed.append(child.name)
        except ValueError:
            continue
    return removed


def main() -> int:
    payload = json.load(sys.stdin)
    file_path = (payload.get("tool_input") or {}).get("file_path")
    if not file_path:
        return 0
    root, keep, max_bytes = settings()
    now = dt.datetime.now()
    backup(Path(file_path), root, max_bytes, now)
    prune(root, keep, now.date())
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"backup_before_write: no backup made ({type(exc).__name__}).", file=sys.stderr)
        sys.exit(0)
