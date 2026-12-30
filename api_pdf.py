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
from tools import envelope_label, ocr_utils, pdf_utils, result_store
from tools.naming import human_size, output_filename, safe_filename

api_pdf_bp = Blueprint("api_pdf", __name__, url_prefix="/api/pdf")

COMPRESS_MODES = ("max", "ringan", "sedang", "kuat")


class Problem(Exception):
    """A user-facing failure: the message is shown as is."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


@api_pdf_bp.errorhandler(Problem)
def _problem(e: Problem):
    return error(str(e), e.status)


def _uploaded_pdf(field: str = "pdf"):
    f = request.files.get(field)
    return f if f and f.filename else None


def _stored_pdf(source: str):
    """(bytes, stem) of a PDF kept by /open. 410 tells the page it can upload the file again."""
    found = result_store.get(source)
    if not found:
        raise Problem("File sumber sudah kedaluwarsa. Pilih file PDF lagi.", 410)
    path, name, _ = found
    return path.read_bytes(), Path(name).stem


def _read_pdf():
    """(bytes, stem) of the PDF to work on: a stored source (`source`, from /open) or a direct upload (`pdf`)."""
    sid = request.form.get("source", "")
    if sid:
        return _stored_pdf(sid)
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
            if not doc.is_pdf:  # fitz looks at the content, so it also opens an image named .pdf
                raise Problem("File ini bukan PDF yang bisa dibaca.")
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


def _max_bytes() -> int:
    """The size limit from the max_value and max_unit fields."""
    try:
        value = float(request.form.get("max_value", "").replace(",", "."))
        if not 0 <= value < 1e9:  # also refuses nan and inf
            raise ValueError
    except ValueError:
        raise Problem("Isi ukuran maksimal dengan angka.")
    unit = request.form.get("max_unit", "MB")
    if unit not in ("KB", "MB"):
        raise Problem("Satuan ukuran harus KB atau MB.")
    max_bytes = round(value * (1024 * 1024 if unit == "MB" else 1024))
    if max_bytes < 10 * 1024:
        raise Problem("Ukuran maksimal minimal 10 KB.")
    return max_bytes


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

    max_bytes = _max_bytes() if mode == "max" else None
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
    """Keep an uploaded PDF so the page tools can work on it without uploading it again.
    With images=1 an image is accepted too and becomes a one-page A4 PDF."""
    f = _uploaded_pdf()
    if not f:
        return error("Pilih file PDF.")
    name = safe_filename(f.filename)
    if request.form.get("images") == "1" and Path(name).suffix.lower() != ".pdf":
        with _workdir() as d:
            image, out = d / f"image{Path(name).suffix}", d / "out.pdf"
            f.save(image)
            try:
                pdf_utils.merge_documents([image], out)
            except (ValueError, OSError) as e:
                raise Problem("File ini bukan PDF atau gambar yang bisa dibaca.") from e
            data = out.read_bytes()
        name = f"{Path(name).stem}.pdf"
    else:
        data = f.read()
    pages = _page_count(data)
    stored = store_file(data, name, "application/pdf")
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


def _unique_names(names):
    """Same-named uploads must not overwrite each other: the second a.png becomes a-2.png."""
    out: list = []
    for name in names:
        candidate, n = name, 1
        while candidate in out:
            n += 1
            candidate = f"{Path(name).stem}-{n}{Path(name).suffix}"
        out.append(candidate)
    return out


@api_pdf_bp.post("/images-to-pdf")
def images_to_pdf():
    files = [f for f in request.files.getlist("images") if f.filename]
    if not files:
        raise Problem("Pilih minimal 1 gambar.")
    raw_kb = request.form.get("max_kb", "").strip()
    if raw_kb and (not raw_kb.isdigit() or int(raw_kb) < 10):
        raise Problem("Ukuran maks harus angka minimal 10 KB.")
    with _workdir() as d:
        paths = []
        for f, name in zip(files, _unique_names([safe_filename(Path(f.filename).name) for f in files])):
            p = d / name
            f.save(p)
            paths.append(p)
        out = d / "images.pdf"
        try:
            pdf_utils.images_to_pdf(paths, out, int(raw_kb) if raw_kb else None)
        except OSError as e:  # PIL.UnidentifiedImageError is an OSError
            raise Problem("Salah satu file bukan gambar yang bisa dibaca.") from e
        data = out.read_bytes()
    result = _pdf_result(data, f"{Path(files[0].filename).stem}_ke-pdf")
    result["pages"] = len(files)
    if raw_kb:
        result["warning"] = None if len(data) <= int(raw_kb) * 1024 else f"Belum sampai {raw_kb}KB: ini yang paling kecil yang bisa dicapai."
    return jsonify(result)


@api_pdf_bp.post("/to-images")
def to_images():
    files = [f for f in request.files.getlist("pdfs") if f.filename]
    if not files:
        raise Problem("Pilih minimal 1 file PDF.")
    fmt = request.form.get("fmt", "PNG").upper()
    if fmt not in ("PNG", "JPEG", "TIFF"):
        raise Problem("Format gambar tidak dikenal.")
    raw_dpi = request.form.get("dpi", "").strip() or "150"
    if not raw_dpi.isdigit() or not 50 <= int(raw_dpi) <= 600:
        raise Problem("DPI harus angka 50-600.")
    dpi = int(raw_dpi)
    ext, mime = {"PNG": ("png", "image/png"), "JPEG": ("jpg", "image/jpeg"), "TIFF": ("tiff", "image/tiff")}[fmt]

    with _workdir() as d:
        outs = []
        for f, name in zip(files, _unique_names([safe_filename(Path(f.filename).name) for f in files])):
            data = f.read()
            _page_count(data)
            src = d / name
            src.write_bytes(data)
            for n, img in enumerate(pdf_utils.render_pages(src, dpi), start=1):
                out = d / f"{src.stem}_page{n:03d}.{ext}"
                img.save(out, fmt)
                outs.append(out)
        base = f"{Path(files[0].filename).stem}_pages" if len(files) == 1 else "pdf_pages"
        return jsonify({
            "files": [store_file(o.read_bytes(), o.name, mime) for o in outs],
            "zip": _zip_of(outs, output_filename(request.form.get("filename", ""), base, "zip")),
        })


TEXT_PREVIEW_LIMIT = 200_000


@api_pdf_bp.post("/text")
def text():
    data, stem = _read_pdf()
    _page_count(data)
    with _workdir() as d:
        src, out = d / "source.pdf", d / "text.txt"
        src.write_bytes(data)
        full = pdf_utils.extract_text(src, out)
        stored = store_file(out.read_bytes(), output_filename(request.form.get("filename", ""), stem, "txt"), "text/plain")
    return jsonify({
        "files": [stored],
        "text": full[:TEXT_PREVIEW_LIMIT],
        "truncated": len(full) > TEXT_PREVIEW_LIMIT,
        "empty": not full.strip(),
    })


def _pdf_date(raw) -> str:
    """'D:20240131093000+07'00'' -> '2024-01-31 09:30'; anything else is shown as it is."""
    import re

    m = re.match(r"D:(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?", str(raw or ""))
    if not m:
        return str(raw or "")
    y, mo, dd, hh, mi = m.groups()
    return f"{y}-{mo}-{dd}" + (f" {hh}:{mi or '00'}" if hh else "")


@api_pdf_bp.post("/info")
def info():
    data, stem = _read_pdf()
    total = _page_count(data)
    with _workdir() as d:
        src = d / "source.pdf"
        src.write_bytes(data)
        meta = pdf_utils.pdf_info(src)
    sizes: dict = {}
    for w, h in meta["page_sizes"]:
        key = (round(w * 25.4 / 72), round(h * 25.4 / 72))  # points -> mm
        sizes[key] = sizes.get(key, 0) + 1
    return jsonify({
        "name": request.files["pdf"].filename if "pdf" in request.files else f"{stem}.pdf",
        "sizeLabel": human_size(len(data)),
        "pages": total,
        "title": str(meta["title"] or ""),
        "author": str(meta["author"] or ""),
        "subject": str(meta["subject"] or ""),
        "creator": str(meta["creator"] or ""),
        "producer": str(meta["producer"] or ""),
        "created": _pdf_date(meta["creation_date"]),
        "modified": _pdf_date(meta["modification_date"]),
        "pageSizes": [{"widthMm": w, "heightMm": h, "count": c} for (w, h), c in sizes.items()],
    })


@api_pdf_bp.post("/markdown")
def markdown():
    sources = []
    text_in = request.form.get("text", "").strip()
    if text_in:
        sources.append(("markdown", text_in))
    for f in request.files.getlist("files"):
        if f.filename:
            sources.append((Path(f.filename).stem, f.read().decode("utf-8", errors="replace")))
    if not sources:
        raise Problem("Isi teks atau pilih minimal 1 file .md.")
    custom = request.form.get("filename", "")
    with _workdir() as d:
        outs = []
        seen: dict = {}
        try:
            for stem, md in sources:
                stem = safe_filename(stem)
                seen[stem] = seen.get(stem, 0) + 1
                out = d / (f"{stem}.pdf" if seen[stem] == 1 else f"{stem}-{seen[stem]}.pdf")
                pdf_utils.markdown_to_pdf(md, out)
                outs.append(out)
        except RuntimeError as e:
            raise Problem(str(e)) from e
        if len(outs) == 1:
            name = output_filename(custom, f"{sources[0][0]}_ke-pdf", "pdf")
            return jsonify({"files": [store_file(outs[0].read_bytes(), name, "application/pdf")]})
        return jsonify({
            "files": [store_file(o.read_bytes(), o.name, "application/pdf") for o in outs],
            "zip": _zip_of(outs, output_filename(custom, "markdown_ke-pdf", "zip")),
        })


@api_pdf_bp.post("/sections")
def sections():
    data, stem = _read_pdf()
    total = _page_count(data)
    try:
        parts = pdf_utils.parse_page_sections(request.form.get("sections", ""))
    except ValueError as e:
        raise Problem(str(e)) from e
    for label, pages in parts:
        if pages[0] < 1 or pages[-1] > total:
            raise Problem(f"{label}: halaman di luar isi PDF (PDF ini {total} halaman).")
    with _workdir() as d:
        src = d / "source.pdf"
        src.write_bytes(data)
        out_dir = d / "sections"
        out_dir.mkdir()
        outs = []
        for (_, pages), name in zip(parts, _unique_names([f"{safe_filename(label)[:80]}.pdf" for label, _ in parts])):
            out = out_dir / name
            pdf_utils.extract_pages(src, out, pages)
            outs.append(out)
        return jsonify({
            "files": [store_file(o.read_bytes(), o.name, "application/pdf") for o in outs],
            "zip": _zip_of(outs, output_filename(request.form.get("filename", ""), f"{stem}_bagian", "zip")),
        })


def _convert_each(convert, suffix: str, mime: str, zip_base: str):
    """Run convert(upload, workdir, stem, out_path) on every uploaded file. One bad file does not lose the others:
    it is reported in `failed`. Only when nothing worked is the answer an error."""
    uploads = [f for f in request.files.getlist("files") if f.filename]
    if not uploads:
        raise Problem("Pilih minimal 1 file.")
    custom = request.form.get("filename", "")
    ext = suffix.rsplit(".", 1)[-1]
    # one shared extension, so scan.pdf and scan.png do not end up with the same output name
    stems = [Path(n).stem for n in _unique_names([f"{safe_filename(Path(f.filename).stem)}.pdf" for f in uploads])]
    outs, failed = [], []
    with _workdir() as d:
        out_dir = d / "out"
        out_dir.mkdir()
        for f, stem in zip(uploads, stems):
            out = out_dir / f"{stem}{suffix}"
            try:
                convert(f, d, stem, out)
                outs.append(out)
            except Problem as e:
                failed.append({"name": f.filename, "error": str(e)})
        if not outs:
            raise Problem(" ".join(f"{x['name']}: {x['error']}" for x in failed))
        if len(outs) == 1:
            name = output_filename(custom, "", ext) if custom.strip() else outs[0].name
            return jsonify({"files": [store_file(outs[0].read_bytes(), name, mime)], "zip": None, "failed": failed})
        return jsonify({
            "files": [store_file(o.read_bytes(), o.name, mime) for o in outs],
            "zip": _zip_of(outs, output_filename(custom, zip_base, "zip")),
            "failed": failed,
        })


@api_pdf_bp.post("/to-word")
def to_word():
    def convert(f, d, stem, out):
        data = f.read()
        _page_count(data)
        src = d / f"{stem}.pdf"
        src.write_bytes(data)
        try:
            pdf_utils.pdf_to_docx(src, out)
        except Exception as e:  # pdf2docx raises all kinds of errors on unusual layouts
            raise Problem(f"Gagal diubah ke Word ({e}).") from e

    return _convert_each(convert, ".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "pdf-ke-word")


def _ocr_each(suffix: str, zip_base: str, images: bool):
    language = request.form.get("language", "ind+eng")
    if language not in ("ind+eng", "ind", "eng"):
        raise Problem("Bahasa tidak dikenal.")
    if not ocr_utils.ocr_available():
        raise Problem("Tesseract/Ghostscript belum terpasang. Pasang: brew install tesseract tesseract-lang ghostscript")

    def convert(f, d, stem, out):
        src = d / f"{stem}.pdf"
        if images and Path(f.filename).suffix.lower() != ".pdf":
            image = d / f"{stem}_image"
            f.save(image)
            try:
                pdf_utils.images_to_pdf([image], src)
            except OSError as e:  # PIL.UnidentifiedImageError is an OSError
                raise Problem("Bukan PDF atau gambar yang bisa dibaca.") from e
        else:
            data = f.read()
            _page_count(data)
            src.write_bytes(data)
        ok, message = ocr_utils.ocr_to_searchable_pdf(src, out, language)
        if not ok:
            raise Problem(message)

    return _convert_each(convert, suffix, "application/pdf", zip_base)


@api_pdf_bp.post("/to-pdfa")
def to_pdfa():
    return _ocr_each("_pdfa.pdf", "pdf-a", images=False)


@api_pdf_bp.post("/ocr")
def ocr():
    return _ocr_each("_ocr.pdf", "hasil-ocr", images=True)


@api_pdf_bp.get("/envelope-presets")
def envelope_presets():
    return jsonify([{"label": label, "width": w, "height": h} for label, w, h in envelope_label.SIZE_PRESETS.values()])


@api_pdf_bp.post("/envelope-label")
def envelope():
    try:
        labels = envelope_label.clean_labels(request.form.get("labels", "").splitlines())
    except ValueError as e:
        raise Problem(str(e)) from e
    try:
        width, height = (float(request.form.get(k, "").replace(",", ".")) for k in ("width_mm", "height_mm"))
    except ValueError:
        raise Problem("Isi ukuran amplop dengan angka.")
    if not (10 <= width <= 500 and 10 <= height <= 500):
        raise Problem("Ukuran amplop harus 10-500 mm.")
    with _workdir() as d:
        out = d / "labels.pdf"
        envelope_label.export_pdf(labels, out, width, height)
        result = _pdf_result(out.read_bytes(), "label-amplop")
    result["pages"] = len(labels)
    return jsonify(result)


@api_pdf_bp.post("/arrange")
def arrange():
    """Build PDFs from page tiles (see pdf_utils.arrange_pages); `sources` are ids from /open."""
    try:
        ids, layout, cuts = (json.loads(request.form.get(k, "")) for k in ("sources", "layout", "cuts"))
    except ValueError:
        ids = layout = cuts = None
    if not (isinstance(ids, list) and ids and isinstance(cuts, list) and isinstance(layout, list) and all(isinstance(t, dict) for t in layout)):
        raise Problem("Susunan halaman tidak valid.")
    sources = [_stored_pdf(str(i)) for i in ids]
    max_bytes = _max_bytes() if request.form.get("max_value", "").strip() else None
    custom = request.form.get("filename", "")
    base = Path(output_filename(custom, f"{sources[0][1]}_diatur", "pdf")).stem
    too_big: list = []
    with _workdir() as d:
        try:
            outs = pdf_utils.arrange_pages([data for data, _ in sources], layout, cuts, d, base, max_bytes, too_big)
        except (ValueError, TypeError) as e:
            raise Problem(str(e)) from e
        return jsonify({
            "files": [store_file(o.read_bytes(), o.name, "application/pdf") for o in outs],
            "zip": _zip_of(outs, f"{base}.zip") if len(outs) > 1 else None,
            "pages": len(layout),
            "warning": " ".join(f"{name} masih {human_size(size)}, tidak bisa diperkecil sampai {human_size(max_bytes)}." for name, size in too_big) or None,
        })
