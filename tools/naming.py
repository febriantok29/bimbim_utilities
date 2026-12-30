"""File-name and size helpers shared by the HTML routes (app.py) and the JSON API."""
from __future__ import annotations

import re
from datetime import datetime


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.0f}TB"


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "", name).strip() or "file"


def output_filename(custom_name: str, default_base: str, ext: str) -> str:
    if custom_name and custom_name.strip():
        name = safe_filename(custom_name.strip())
        return name if name.lower().endswith(f".{ext.lower()}") else f"{name}.{ext}"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{default_base}_{stamp}.{ext}"


def slugify(text: str, max_len: int = 30) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip()).strip("-").lower()
    return (slug or "item")[:max_len]
