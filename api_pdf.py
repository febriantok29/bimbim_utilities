"""JSON API for the PDF tools of the new UI. Each route wraps the same tools/ function as the page it replaces."""
from __future__ import annotations

import json
import tempfile
import zipfile
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

from flask import Blueprint, Response, jsonify, request

from api import error, store_file
from tools import pdf_utils, result_store
from tools.naming import human_size, output_filename, safe_filename

api_pdf_bp = Blueprint("api_pdf", __name__, url_prefix="/api/pdf")

COMPRESS_MODES = ("max", "ringan", "sedang", "kuat")


class Problem(Exception):
    """A user-facing failure: the message is shown as is, status 400."""


@api_pdf_bp.errorhandler(Problem)
def _problem(e: Problem):
    return error(str(e))


def _uploaded_pdf(field: str = "pdf"):
    f = request.files.get(field)
    return f if f and f.filename else None


def _read_pdf():
    """(bytes, stem) of the PDF to work on: a stored source (`source`, from /open) or a direct upload (`pdf`)."""
    sid = request.form.get("source", "")
    if sid:
        found = result_store.get(sid)
        if not found:
            raise Problem("File sumber sudah kedaluwarsa. Pilih file PDF lagi.")
        path, name, _ = found
        return path.read_bytes(), Path(name).stem
    f = _uploaded_pdf()
    if not f:
        raise Problem("Pilih file PDF.")
    return f.read(), Path(f.filename).stem


@contextmanager
def _workdir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


def _page_count(data: bytes) -> int:
    """Page count of a readable, unlocked PDF; anything else is a Problem."""
    import fitz

    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise Problem("PDF ini dikunci dengan password.")
            return doc.page_count
    except Problem:
        raise
    except Exception as e:
        raise Problem("File ini bukan PDF yang bisa dibaca.") from e


def _int_list(field: str, label: str) -> list:
    """A JSON array of integers from a form field."""
    try:
        value = json.loads(request.form.get(field, ""))
    except ValueError:
        value = None
    if not isinstance(value, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in value):
        raise Problem(f"{label} tidak valid.")
    return value


def _pdf_result(data: bytes, default_base: str):
    name = output_filename(request.form.get("filename", ""), default_base, "pdf")
    return {"files": [store_file(data, name, "application/pdf")]}


def _zip_of(paths, name: str) -> dict:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            z.write(p, p.name)
    return store_file(buf.getvalue(), name, "application/zip")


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


@api_pdf_bp.post("/open")
def open_source():
    """Keep an uploaded PDF so the page tools can work on it without uploading it again."""
    f = _uploaded_pdf()
    if not f:
        return error("Pilih file PDF.")
    data = f.read()
    pages = _page_count(data)
    stored = store_file(data, safe_filename(f.filename), "application/pdf")
    return jsonify({"source": stored["id"], "name": stored["name"], "sizeLabel": stored["sizeLabel"], "pages": pages})


@api_pdf_bp.get("/thumb/<source>/<int:page>")
def thumb(source: str, page: int):
    import fitz

    found = result_store.get(source)
    if not found:
        return error("File sumber sudah kedaluwarsa.", 404)
    with fitz.open(found[0], filetype="pdf") as doc:
        if not 1 <= page <= doc.page_count:
            return error("Halaman tidak ada.", 404)
        png = doc[page - 1].get_pixmap(dpi=60, alpha=False).tobytes("png")
    return Response(png, mimetype="image/png", headers={"Cache-Control": "private, max-age=600"})


def _selected_pages(total: int, verb: str) -> list:
    pages = _int_list("pages", "Daftar halaman")
    if not pages:
        raise Problem(f"Pilih halaman yang mau {verb}.")
    bad = sorted({n for n in pages if not 1 <= n <= total})
    if bad:
        raise Problem(f"Halaman {', '.join(map(str, bad))} tidak ada (PDF ini {total} halaman).")
    return pages


@api_pdf_bp.post("/extract")
def extract():
    data, stem = _read_pdf()
    pages = _selected_pages(_page_count(data), "diambil")
    with _workdir() as d:
        src, out = d / "source.pdf", d / "out.pdf"
        src.write_bytes(data)
        pdf_utils.extract_pages(src, out, pages)
        return jsonify(_pdf_result(out.read_bytes(), f"{stem}_diambil"))


@api_pdf_bp.post("/delete")
def delete():
    data, stem = _read_pdf()
    total = _page_count(data)
    pages = _selected_pages(total, "dihapus")
    if len(set(pages)) >= total:
        raise Problem("Tidak bisa menghapus semua halaman.")
    with _workdir() as d:
        src, out = d / "source.pdf", d / "out.pdf"
        src.write_bytes(data)
        pdf_utils.delete_pages(src, out, pages)
        return jsonify(_pdf_result(out.read_bytes(), f"{stem}_dihapus"))


@api_pdf_bp.post("/rotate")
def rotate():
    data, stem = _read_pdf()
    total = _page_count(data)
    try:
        raw = json.loads(request.form.get("rotations", ""))
        pairs = [(int(page), int(angle)) for page, angle in raw.items()]
    except (ValueError, AttributeError, TypeError):
        raise Problem("Data putar tidak valid.")
    pairs = [(p, a) for p, a in pairs if a % 360]
    if not pairs:
        raise Problem("Putar minimal satu halaman.")
    for page, angle in pairs:
        if not 1 <= page <= total:
            raise Problem(f"Halaman {page} tidak ada (PDF ini {total} halaman).")
        if angle % 90:
            raise Problem("Sudut putar harus kelipatan 90.")
    with _workdir() as d:
        src, out = d / "source.pdf", d / "out.pdf"
        src.write_bytes(data)
        pdf_utils.rotate_pages(src, out, pairs)
        return jsonify(_pdf_result(out.read_bytes(), f"{stem}_diputar"))


@api_pdf_bp.post("/split")
def split():
    data, stem = _read_pdf()
    total = _page_count(data)
    raw = request.form.get("pages_per_file", "1").strip()
    if not raw.isdigit() or int(raw) < 1:
        raise Problem("Halaman per file harus angka minimal 1.")
    per_file = int(raw)
    with _workdir() as d:
        src = d / f"{safe_filename(stem)}.pdf"
        src.write_bytes(data)
        out_dir = d / "split"
        out_dir.mkdir()
        parts = pdf_utils.split_pdf(src, out_dir, per_file)
        files = [store_file(p.read_bytes(), p.name, "application/pdf") for p in parts]
        archive = _zip_of(parts, output_filename(request.form.get("filename", ""), f"{stem}_split", "zip"))
    return jsonify({"files": files, "zip": archive, "pages": total})


@api_pdf_bp.post("/merge")
def merge():
    files = [f for f in request.files.getlist("files") if f.filename]
    if len(files) < 2:
        raise Problem("Pilih minimal 2 file (PDF atau gambar) untuk digabung.")
    output = request.form.get("output", "pdf")
    fmt = request.form.get("fmt", "PNG").upper()
    if output not in ("pdf", "image_pages", "image_long") or fmt not in ("PNG", "JPEG"):
        raise Problem("Pilihan hasil tidak dikenal.")
    raw_dpi = request.form.get("dpi", "").strip() or "150"
    if not raw_dpi.isdigit() or not 72 <= int(raw_dpi) <= 300:
        raise Problem("DPI harus angka 72-300.")
    dpi = int(raw_dpi)

    custom = request.form.get("filename", "")
    base = f"{Path(files[0].filename).stem}_gabungan"
    with _workdir() as d:
        paths = []
        for i, f in enumerate(files, start=1):
            p = d / f"{i:03d}_{safe_filename(Path(f.filename).name)}"  # the prefix keeps the order and prevents duplicate names
            f.save(p)
            paths.append(p)
        merged = d / "merged.pdf"
        try:
            pdf_utils.merge_documents(paths, merged)
            if output == "pdf":
                return jsonify({"files": [store_file(merged.read_bytes(), output_filename(custom, base, "pdf"), "application/pdf")]})

            ext, mime = ("png", "image/png") if fmt == "PNG" else ("jpg", "image/jpeg")
            save_kw = {"quality": 90} if fmt == "JPEG" else {}
            pages = pdf_utils.render_pages(merged, dpi)
            out_dir = d / "images"
            out_dir.mkdir()
            if output == "image_long":
                out = out_dir / output_filename(custom, f"{base}_panjang", ext)
                pdf_utils.stack_vertical(pages).save(out, fmt, **save_kw)
                return jsonify({"files": [store_file(out.read_bytes(), out.name, mime)]})
            outs = []
            for n, img in enumerate(pages, start=1):
                out = out_dir / f"{Path(base).name}_page{n:03d}.{ext}"
                img.save(out, fmt, **save_kw)
                outs.append(out)
            return jsonify({
                "files": [store_file(o.read_bytes(), o.name, mime) for o in outs],
                "zip": _zip_of(outs, output_filename(custom, f"{base}_halaman", "zip")),
            })
        except ValueError as e:
            raise Problem(str(e)) from e
