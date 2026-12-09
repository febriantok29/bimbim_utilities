#!/usr/bin/env python3
"""Bangun satu file HTML mandiri untuk Filter Formasi CASN.

  .venv/bin/python casn_offline/build.py --untuk "nama"   # -> casn_offline/dibagikan/<nama>/formasi-casn.html
  .venv/bin/python casn_offline/build.py --dari ~/Downloads/formasi-bkn.json   # impor data baru ke cache, lalu bangun dengan --untuk
  .venv/bin/python casn_offline/build.py --untuk "nama" --fresh   # sinkron dari BKN dulu (butuh `requests`; BKN kini memblokir program)

Data, CSS, dan JS tertanam di file itu, jadi tinggal klik dua kali (tanpa internet, tanpa instalasi).
"""
from __future__ import annotations

import argparse
import base64
import gzip
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "private"))  # modul lokal opsional, tidak ikut git
try:
    import ext
except ImportError:
    ext = None
ROOT = HERE.parent
SRC = HERE / "src"  # sumber (jarang disentuh); hasil build ada di folder ini
CACHE = ROOT / "cache" / "casn_formasi.json.gz"
OUT_DIR = HERE / "dibagikan"
EXTRA = HERE / "private" / "ext.js"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def slug(nama: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nama.lower()).strip("-") or "salinan"


def script(path: Path) -> str:
    # "</script" di dalam string JS (render.js menulis tag <script>) akan menutup blok inline lebih awal
    return path.read_text(encoding="utf-8").replace("</script", "<\\/script")


def import_file(path: Path) -> str | None:
    """Masukkan file hasil skrip ambil-data ke cache (lihat casn_formasi.import_data). Mengembalikan pesan error, atau None."""
    sys.path.insert(0, str(ROOT))
    try:
        from tools import casn_formasi
        data = casn_formasi.import_data(path.read_bytes())
    except (OSError, ImportError, RuntimeError) as e:
        return str(e)
    d = data["diff"]
    print(f"Data diimpor: {data['count']:,} formasi (baru {d['added']:,}, hilang {d['removed']:,}, berubah {d['changed']:,}).")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fresh", action="store_true", help="sinkron data dari BKN dulu")
    ap.add_argument("--dari", metavar="FILE", help="impor data dari file JSON hasil casn_ambil_data_bkn.js")
    ap.add_argument("--untuk", metavar="NAMA", help="nama salinan ini, dipakai sebagai nama folder hasil (wajib untuk membangun)")
    if ext:
        ext.add_args(ap)
    args = ap.parse_args()

    if ext and ext.handle(args):
        return 0
    if not args.untuk and not args.dari:
        ap.error('sebutkan nama salinan: --untuk "nama"')

    if args.dari:
        err = import_file(Path(args.dari).expanduser())
        if err:
            print(f"Impor gagal: {err}\nCache lama tidak diubah.", file=sys.stderr)
            return 1

    if not args.untuk:
        print('Data sudah masuk cache. Bangun salinan dengan: build.py --untuk "nama"')
        return 0

    if args.fresh:
        sys.path.insert(0, str(ROOT))
        try:
            from tools import casn_formasi
            casn_formasi.sync()
        except (ImportError, RuntimeError) as e:
            print(f"Sinkron gagal: {e}\nPakai .venv/bin/python, atau jalankan tanpa --fresh untuk memakai cache lama.", file=sys.stderr)
            return 1

    if not CACHE.exists():
        print("Belum ada cache data. Jalankan dengan --fresh (lewat .venv/bin/python) sekali.", file=sys.stderr)
        return 1
    raw = CACHE.read_bytes()
    meta = json.loads(gzip.decompress(raw))
    fetched = datetime.fromisoformat(meta["fetched_at"]).astimezone()
    date = f"{fetched.day} {MONTHS[fetched.month - 1]} {fetched.year}"
    ver, note = "", ""
    if ext:
        meta["rows"], blob, ver, note = ext.prepare(args.untuk, meta, date)
    else:
        blob = gzip.compress(json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)

    page = (SRC / "template.html").read_text(encoding="utf-8")
    static = ROOT / "static"
    guide = (static / "casn_update_guide.html").read_text(encoding="utf-8").replace(
        "@@SCRIPT@@", html.escape((static / "casn_ambil_data_bkn.js").read_text(encoding="utf-8"), quote=False))
    parts = {
        "@@CSS@@": (ROOT / "static" / "style.css").read_text(encoding="utf-8"),
        "@@EXTRA@@": script(EXTRA) if EXTRA.exists() else "",
        "@@ENGINE@@": script(SRC / "engine.js"),
        "@@RENDER@@": script(SRC / "render.js"),
        "@@FILTER@@": script(ROOT / "static" / "casn_filter.js"),
        "@@STANDALONE@@": script(SRC / "standalone.js"),
        "@@DATE@@": date,
        "@@FETCHED@@": meta["fetched_at"],
        "@@GUIDE@@": guide,
        "@@UPDATE@@": script(static / "casn_update.js"),
        "@@VER@@": ver,
        "@@DATA@@": base64.b64encode(blob).decode("ascii"),
    }
    for marker, value in parts.items():
        assert page.count(marker) == 1, marker
        page = page.replace(marker, value)
    page = page.replace("bimbim.casn.", "casn.")  # kunci penyimpanan browser; di sumber tetap sama karena dipakai bersama aplikasi
    assert "bimbim" not in page.lower(), "nama proyek masih ada di hasil"

    out = OUT_DIR / slug(args.untuk) / "formasi-casn.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    age = (datetime.now(timezone.utc) - fetched).days
    print(f"{out.relative_to(ROOT)}  {out.stat().st_size / 1e6:.1f} MB  |  {meta['count']:,} formasi, data per {date}{note}")
    if age >= 1 and not args.fresh:
        print(f"Data berumur {age} hari. Ambil data baru lewat panduan 'Perbarui data', lalu bangun lagi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
