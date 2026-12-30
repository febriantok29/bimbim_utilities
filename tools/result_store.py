"""Short-lived storage for generated files, so the API can hand out a download URL instead of a base64 blob.

Files live in a temp folder under a random id and are deleted after TTL seconds. Cleanup runs whenever the
store is used (no background thread); the ids are 128-bit random, so they cannot be guessed.
"""
from __future__ import annotations

import json
import re
import secrets
import shutil
import tempfile
import time
from pathlib import Path
from typing import Optional, Tuple

TTL = 30 * 60
_ID = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def _root() -> Path:
    root = Path(tempfile.gettempdir()) / "bimbim-results"
    root.mkdir(exist_ok=True)
    return root


def sweep(now: Optional[float] = None) -> int:
    """Delete every entry older than TTL. Returns how many were removed."""
    now = time.time() if now is None else now
    removed = 0
    for entry in _root().iterdir():
        if entry.is_dir() and now - entry.stat().st_mtime > TTL:
            shutil.rmtree(entry, ignore_errors=True)
            removed += 1
    return removed


def put(data: bytes, name: str, mime: str = "application/octet-stream") -> str:
    """Store bytes under a new id and return the id."""
    sweep()
    result_id = secrets.token_urlsafe(16)
    folder = _root() / result_id
    folder.mkdir()
    (folder / "data").write_bytes(data)
    (folder / "meta.json").write_text(json.dumps({"name": name, "mime": mime}))
    return result_id


def get(result_id: str) -> Optional[Tuple[Path, str, str]]:
    """(path, filename, mime) for a live id, else None. Anything that is not a well-formed id is None."""
    sweep()
    if not _ID.match(result_id or ""):
        return None
    folder = _root() / result_id
    try:
        meta = json.loads((folder / "meta.json").read_text())
    except (OSError, ValueError):
        return None
    return folder / "data", meta["name"], meta["mime"]


def delete(result_id: str) -> bool:
    if not _ID.match(result_id or ""):
        return False
    folder = _root() / result_id
    existed = folder.is_dir()
    shutil.rmtree(folder, ignore_errors=True)
    return existed
