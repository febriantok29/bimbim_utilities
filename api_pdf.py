"""JSON API for the PDF tools of the new UI. Each route wraps the same tools/ function as the page it replaces."""
from __future__ import annotations

from pathlib import Path

from flask import Blueprint, jsonify, request

from api import error, store_file
from tools import pdf_utils
from tools.naming import human_size, output_filename

api_pdf_bp = Blueprint("api_pdf", __name__, url_prefix="/api/pdf")

COMPRESS_MODES = ("max", "ringan", "sedang", "kuat")


def _uploaded_pdf(field: str = "pdf"):
    f = request.files.get(field)
    return f if f and f.filename else None


@api_pdf_bp.post("/compress")
def compress():
    f = _uploaded_pdf()
    if not f:
        return error("Pilih file PDF.")
    mode = request.form.get("mode", "max")
    if mode not in COMPRESS_MODES:
        return error("Cara mengecilkan tidak dikenal.")

    max_bytes = None
    if mode == "max":
        try:
            value = float(request.form.get("max_value", "").replace(",", "."))
        except ValueError:
            return error("Isi ukuran maksimal dengan angka.")
        unit = request.form.get("max_unit", "MB")
        if unit not in ("KB", "MB"):
            return error("Satuan ukuran harus KB atau MB.")
        max_bytes = round(value * (1024 * 1024 if unit == "MB" else 1024))
        if max_bytes < 10 * 1024:
            return error("Ukuran maksimal minimal 10 KB.")

    data = f.read()
    try:
        compressed, reached = pdf_utils.compress_pdf(data, None if mode == "max" else mode, max_bytes)
    except ValueError as e:
        return error(str(e))

    name = output_filename(request.form.get("filename", ""), f"{Path(f.filename).stem}_kompres", "pdf")
    return jsonify({
        "files": [store_file(compressed, name, "application/pdf")],
        "beforeLabel": human_size(len(data)),
        "afterLabel": human_size(len(compressed)),
        "saved": round(100 * (1 - len(compressed) / len(data))) if data else 0,
        "unchanged": len(compressed) >= len(data),
        "warning": None if reached else f"Belum sampai {human_size(max_bytes)}: isinya hampir semua teks atau gambarnya sudah kecil, jadi ini yang paling kecil yang bisa dicapai.",
    })
