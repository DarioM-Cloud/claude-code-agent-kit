import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

from backup_before_write import backup, prune

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "backup_before_write.py"
NOW = dt.datetime(2026, 6, 1, 9, 30, 0)


def test_copies_the_file_and_writes_the_index(tmp_path):
    source = tmp_path / "work" / "notes.md"
    source.parent.mkdir()
    source.write_text("version 1", encoding="utf-8")
    root = tmp_path / "backups"
    copy = backup(source, root, max_bytes=1024, now=NOW)
    assert copy.read_text(encoding="utf-8") == "version 1"
    assert copy.parent.name == "2026-06-01"
    assert copy.name.startswith("093000_") and copy.name.endswith("_notes.md")
    assert str(source.resolve()) in (root / "index.txt").read_text(encoding="utf-8")


def test_skips_missing_large_and_own_files(tmp_path):
    root = tmp_path / "backups"
    assert backup(tmp_path / "missing.txt", root, 1024, NOW) is None
    big = tmp_path / "big.bin"
    big.write_bytes(b"x" * 2048)
    assert backup(big, root, 1024, NOW) is None
    inside = root / "2026-05-01" / "old.txt"
    inside.parent.mkdir(parents=True)
    inside.write_text("x")
    assert backup(inside, root, 1024, NOW) is None


def test_prune_removes_only_old_dated_folders(tmp_path):
    for name in ("2026-05-01", "2026-05-30", "notes"):
        (tmp_path / name).mkdir()
    removed = prune(tmp_path, keep_days=14, today=dt.date(2026, 6, 1))
    assert removed == ["2026-05-01"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-05-30", "notes"]


def test_prune_on_missing_root(tmp_path):
    assert prune(tmp_path / "nothing", 14, dt.date(2026, 6, 1)) == []


def test_hook_end_to_end(tmp_path):
    target = tmp_path / "file.txt"
    target.write_text("before", encoding="utf-8")
    root = tmp_path / "bk"
    env = {**os.environ, "BACKUP_DIR": str(root)}
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}
    subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
                   env=env, check=True)
    copies = list(root.rglob("*_file.txt"))
    assert len(copies) == 1 and copies[0].read_text(encoding="utf-8") == "before"


def test_hook_never_blocks_on_bad_input():
    result = subprocess.run([sys.executable, str(HOOK)], input="not json", text=True,
                            capture_output=True)
    assert result.returncode == 0
    assert "no backup made" in result.stderr
