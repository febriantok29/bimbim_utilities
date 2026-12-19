from __future__ import annotations

import base64
import hmac
import ipaddress
import mimetypes
import os
import re
import shutil
import tempfile
from urllib.parse import urlsplit
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, flash, redirect, render_template, request, url_for

import api
import registry
from tools import (
    app_release,
    brew_update,
    csv_merger,
    drive_downloader,
    envelope_label,
    flutter_cache_cleanup,
    flutter_cleanup,
    image_converter,
    ocr_utils,
    pdf_utils,
    qr_generator,
    remove_bg_utils,
    text_to_spreadsheet,
    video_converter,
    watermark,
)

app = Flask(__name__)
app.register_blueprint(api.api_bp)
app.secret_key = "bimbim-utilities-dev"


@app.context_processor
def inject_registry():
    tool = registry.active_tool(request.endpoint, request.args)
    return {
        "categories": registry.CATEGORIES,
        "active_tool": tool,
        "active_category": registry.active_category(request.endpoint, tool),
        "tool_count": len(registry.all_tools()),
        "release_running": app_release.is_running(),
        "cross_listed": registry.cross_listed,
        "palette_items": [
            {"key": t["key"], "title": t["title"], "desc": t["desc"], "keywords": t["keywords"],
             "category": c["title"], "url": url_for(t["endpoint"], **t["params"])}
            for c in registry.CATEGORIES for t in c["tools"]
        ],
        "tool_url": lambda t: url_for(t["endpoint"], **t["params"]),
    }


def to_data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    data = base64.b64encode(path.read_bytes()).decode()
    return f"data:{mime};base64,{data}"


PREVIEWABLE_IMAGE_MIMES = {"image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp", "image/svg+xml"}


def as_items(paths: list[Path]) -> list[dict]:
    items = []
    for p in paths:
        mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        items.append({
            "name": p.name,
            "data_uri": to_data_uri(p),
            "size": human_size(p.stat().st_size),
            "previewable": mime in PREVIEWABLE_IMAGE_MIMES,
        })
    return items


def make_zip(paths: list[Path], tmpdir: tempfile.TemporaryDirectory, zip_name: str) -> dict:
    zip_dir = Path(tmpdir.name) / "zip_src"
    zip_dir.mkdir(exist_ok=True)
    for p in paths:
        shutil.copy(p, zip_dir / p.name)
    zip_path = Path(shutil.make_archive(str(Path(tmpdir.name) / "result"), "zip", zip_dir))
    return {"name": zip_name, "data_uri": to_data_uri(zip_path)}


def render_page_thumbnails(pdf_path: Path, tmpdir: tempfile.TemporaryDirectory, dpi: int = 70) -> list[dict]:
    thumb_dir = Path(tmpdir.name) / "thumbs"
    thumb_dir.mkdir(exist_ok=True)
    outputs = pdf_utils.pdf_to_images(pdf_path, thumb_dir, "PNG", dpi)
    return [{"page": i, "data_uri": to_data_uri(p)} for i, p in enumerate(outputs, start=1)]


def human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.0f}TB"


def form_int(name: str, minimum: int, maximum: int | None, label: str) -> int | None:
    """Optional numeric form field: empty -> None, invalid -> ValueError carrying a message for flash."""
    raw = request.form.get(name, "").strip()
    if not raw:
        return None
    if not raw.isdigit() or int(raw) < minimum or (maximum is not None and int(raw) > maximum):
        raise ValueError(f"{label} harus angka {minimum}-{maximum}." if maximum else f"{label} harus angka minimal {minimum}.")
    return int(raw)


def parse_int_list(raw: str) -> list[int]:
    return [int(p.strip()) for p in raw.replace(",", " ").split() if p.strip()]


def slugify(text: str, max_len: int = 30) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip()).strip("-").lower()
    return (slug or "item")[:max_len]


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "", name).strip() or "file"


def output_filename(custom_name: str, default_base: str, ext: str) -> str:
    if custom_name and custom_name.strip():
        name = safe_filename(custom_name.strip())
        return name if name.lower().endswith(f".{ext.lower()}") else f"{name}.{ext}"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{default_base}_{stamp}.{ext}"


@app.route("/")
def index():
    return render_template("index.html")


# ---------------- QR generator ----------------
@app.route("/qr", methods=["GET", "POST"])
def qr_page():
    if request.method == "GET":
        return render_template("qr.html")

    lines = [line.strip() for line in request.form.get("text", "").splitlines() if line.strip()]
    if not lines:
        flash("Teks tidak boleh kosong.")
        return redirect(url_for("qr_page"))

    color_mode = request.form.get("color_mode") == "on"
    tmpdir = tempfile.TemporaryDirectory()
    logo_path = None
    logo_file = request.files.get("logo")
    if logo_file and logo_file.filename:
        logo_path = str(Path(tmpdir.name) / logo_file.filename)
        logo_file.save(logo_path)

    outputs = []
    try:
        for i, text in enumerate(lines, start=1):
            img = qr_generator.build_qr(text, logo_path, color_mode)
            name = "qrcode.png" if len(lines) == 1 else f"{i:02d}_{slugify(text)}.png"
            out_path = Path(tmpdir.name) / name
            img.save(out_path)
            outputs.append(out_path)
    except Exception as e:
        tmpdir.cleanup()
        flash(f"Gagal membuat QR: {e}")
        return redirect(url_for("qr_page"))

    items = as_items(outputs)
    custom_name = request.form.get("filename", "")
    if len(outputs) == 1:
        items[0]["name"] = output_filename(custom_name, f"{slugify(lines[0])}_qr", "png")
        zip_result = None
    else:
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, "qrcodes", "zip"))
    tmpdir.cleanup()
    return render_template("qr.html", result={"files": items, "zip": zip_result})


# ---------------- CSV merger ----------------
@app.route("/csv-merger", methods=["GET", "POST"])
def csv_merger_page():
    if request.method == "GET":
        return render_template("csv_merger.html")

    files = [f for f in request.files.getlist("csv_files") if f.filename]
    if not files:
        flash("Pilih minimal 1 file CSV.")
        return redirect(url_for("csv_merger_page"))

    tmpdir = tempfile.TemporaryDirectory()
    paths = []
    for f in files:
        p = Path(tmpdir.name) / f.filename
        f.save(p)
        paths.append(p)

    merged_df = csv_merger.merge_csvs(paths)
    if merged_df.empty:
        tmpdir.cleanup()
        flash("Tidak ada data valid yang bisa digabungkan.")
        return redirect(url_for("csv_merger_page"))

    out_path = Path(tmpdir.name) / "merged.csv"
    merged_df.to_csv(out_path, index=False)
    result = {
        "preview_html": merged_df.head(50).to_html(index=False),
        "total_rows": len(merged_df),
        "shown_rows": min(50, len(merged_df)),
        "data_uri": to_data_uri(out_path),
        "filename": output_filename(request.form.get("filename", ""), "mutasi-gabungan", "csv"),
    }
    tmpdir.cleanup()
    return render_template("csv_merger.html", result=result)


# ---------------- Image converter ----------------
@app.route("/image-converter", methods=["GET", "POST"])
def image_converter_page():
    # ?mode=compress only selects a display preset; the engine and endpoint are the same as convert
    mode = "compress" if (request.form.get("mode") or request.args.get("mode")) == "compress" else "convert"
    if request.method == "GET":
        return render_template("image_converter.html", mode=mode)

    back = redirect(url_for("image_converter_page", mode=mode))
    files = [f for f in request.files.getlist("images") if f.filename]
    target_format = request.form.get("target_format", "keep" if mode == "compress" else "jpg").strip().lower()
    if not files:
        flash("Pilih minimal 1 gambar.")
        return back
    if target_format != "keep" and target_format not in image_converter.FORMAT_MAP:
        flash("Format tujuan tidak dikenal.")
        return back
    try:
        max_kb = form_int("max_kb", 10, None, "Ukuran maks (KB)")
        quality = form_int("quality", 1, 100, "Kualitas") if mode == "compress" else None
        max_side = form_int("max_side", 50, None, "Sisi terpanjang maks (px)") if mode == "compress" else None
    except ValueError as e:
        flash(str(e))
        return back

    tmpdir = tempfile.TemporaryDirectory()
    input_dir = Path(tmpdir.name) / "input"
    output_dir = Path(tmpdir.name) / "output"
    input_dir.mkdir()

    source_extensions = set()
    for f in files:
        name = Path(f.filename).name
        f.save(input_dir / name)
        source_extensions.add(Path(name).suffix.lstrip("."))

    image_converter.convert_images(input_dir, output_dir, list(source_extensions), target_format, max_kb, quality, max_side)

    outputs = sorted(output_dir.iterdir()) if output_dir.exists() else []
    if not outputs:
        tmpdir.cleanup()
        flash("Proses gagal, tidak ada file dihasilkan.")
        return back

    items = as_items(outputs)
    custom_name = request.form.get("filename", "")
    if len(outputs) == 1:
        if custom_name.strip():
            items[0]["name"] = output_filename(custom_name, "", outputs[0].suffix.lstrip("."))
        zip_result = None
    else:
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, "gambar-dikompres" if mode == "compress" else "gambar-dikonversi", "zip"))
    tmpdir.cleanup()
    return render_template("image_converter.html", mode=mode, result={"files": items, "zip": zip_result})


# ---------------- Watermark ----------------
def watermark_variables() -> list[dict]:
    """The {variables} a watermark text may use, with an example each, for the chips under the text field."""
    example = watermark.variable_values("ktp-budi")
    return [{"token": f"{{{k}}}", "label": label, "example": example[k]} for k, label in watermark.VARIABLES.items()]


@app.route("/watermark", methods=["GET", "POST"])
def watermark_page():
    if request.method == "GET":
        return render_template("watermark.html", variables=watermark_variables())

    back = redirect(url_for("watermark_page"))
    files = [f for f in request.files.getlist("files") if f.filename]
    if not files:
        flash("Pilih minimal 1 gambar atau PDF.")
        return back
    if len(files) > watermark.MAX_FILES:
        flash(f"Maksimal {watermark.MAX_FILES} file sekali proses.")
        return back
    layout = request.form.get("layout", "tiled")
    text = request.form.get("text", "")
    try:
        watermark.render_text(text, "contoh")  # fail early on an empty, too long or unknown-variable text
        size_pct = form_int("size", 2, 15, "Ukuran teks") or 5
        opacity = form_int("opacity", 5, 100, "Transparansi") or 45
        if layout not in watermark.LAYOUTS:
            raise ValueError("Posisi watermark tidak dikenal.")
    except ValueError as e:
        flash(str(e))
        return back

    tmpdir = tempfile.TemporaryDirectory()
    output_dir = Path(tmpdir.name) / "output"
    output_dir.mkdir()
    taken: set[str] = set()
    for f in files:
        name = Path(f.filename).name
        try:
            data, ext = watermark.stamp_file(f.read(), watermark.render_text(text, Path(name).stem), layout, size_pct, opacity)
        except ValueError as e:
            flash(f"{name}: {e}")
            continue
        stem, n = safe_filename(Path(name).stem), 1
        out_name = f"{stem}.{ext}"
        while out_name in taken:  # two uploads with the same name must not overwrite each other
            n += 1
            out_name = f"{stem}-{n}.{ext}"
        taken.add(out_name)
        (output_dir / out_name).write_bytes(data)

    outputs = sorted(output_dir.iterdir())
    if not outputs:
        tmpdir.cleanup()
        return back
    items = as_items(outputs)
    zip_result = make_zip(outputs, tmpdir, output_filename("", "watermark", "zip")) if len(outputs) > 1 else None
    tmpdir.cleanup()  # ID photos are sensitive: nothing stays on disk after the response is built
    return render_template("watermark.html", result={"files": items, "zip": zip_result}, variables=watermark_variables())


# ---------------- Envelope label ----------------
@app.route("/envelope-label", methods=["GET", "POST"])
def envelope_label_page():
    if request.method == "GET":
        return render_template("envelope_label.html", presets=envelope_label.SIZE_PRESETS)

    raw_labels = request.form.get("labels", "").splitlines()
    try:
        labels = envelope_label.clean_labels(raw_labels)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("envelope_label_page"))

    try:
        width_mm = float(request.form.get("width_mm", envelope_label.ENVELOPE_WIDTH_MM))
        height_mm = float(request.form.get("height_mm", envelope_label.ENVELOPE_HEIGHT_MM))
        if width_mm <= 0 or height_mm <= 0:
            raise ValueError
    except ValueError:
        flash("Ukuran amplop tidak valid.")
        return redirect(url_for("envelope_label_page"))

    tmpdir = tempfile.TemporaryDirectory()
    out_path = Path(tmpdir.name) / "envelope_labels.pdf"
    envelope_label.export_pdf(labels, out_path, width_mm, height_mm)
    result = {
        "data_uri": to_data_uri(out_path),
        "filename": output_filename(request.form.get("filename", ""), "label-amplop", "pdf"),
    }
    tmpdir.cleanup()
    return render_template("envelope_label.html", result=result, presets=envelope_label.SIZE_PRESETS)


# ---------------- PDF utils ----------------
@app.route("/pdf-utils")
def pdf_utils_page():
    return render_template("pdf/index.html")


@app.route("/pdf-utils/merge", methods=["GET", "POST"])
def pdf_merge():
    if request.method == "GET":
        return render_template("pdf/merge.html")

    back = redirect(url_for("pdf_merge"))
    files = [f for f in request.files.getlist("files") if f.filename]
    if len(files) < 2:
        flash("Pilih minimal 2 file (PDF atau gambar) untuk digabung.")
        return back
    output = request.form.get("output", "pdf")
    fmt = request.form.get("fmt", "PNG").upper()
    if output not in ("pdf", "image_pages", "image_long") or fmt not in ("PNG", "JPEG"):
        flash("Pilihan hasil tidak dikenal.")
        return back
    try:
        dpi = form_int("dpi", 72, 300, "DPI") or 150
    except ValueError as e:
        flash(str(e))
        return back

    tmpdir = tempfile.TemporaryDirectory()
    paths = []
    for i, f in enumerate(files, start=1):
        p = Path(tmpdir.name) / f"{i:03d}_{Path(f.filename).name}"  # the prefix keeps the order and prevents duplicate names
        f.save(p)
        paths.append(p)

    merged = Path(tmpdir.name) / "merged.pdf"
    custom_name = request.form.get("filename", "")
    default_base = f"{Path(files[0].filename).stem}_gabungan"
    try:
        pdf_utils.merge_documents(paths, merged)
        if output == "pdf":
            result = {"data_uri": to_data_uri(merged), "filename": output_filename(custom_name, default_base, "pdf")}
            return render_template("pdf/merge.html", result=result)

        ext = "png" if fmt == "PNG" else "jpg"
        pages = pdf_utils.render_pages(merged, dpi)
        out_dir = Path(tmpdir.name) / "images"
        out_dir.mkdir()
        if output == "image_long":
            out = out_dir / output_filename(custom_name, f"{default_base}_panjang", ext)
            pdf_utils.stack_vertical(pages).save(out, fmt, **({"quality": 90} if fmt == "JPEG" else {}))
            outputs = [out]
        else:
            outputs = []
            for n, img in enumerate(pages, start=1):
                out = out_dir / f"{Path(default_base).name}_page{n:03d}.{ext}"
                img.save(out, fmt, **({"quality": 90} if fmt == "JPEG" else {}))
                outputs.append(out)
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, f"{default_base}_halaman", "zip")) if output == "image_pages" else None
        return render_template("pdf/merge.html", result={"files": as_items(outputs), "zip": zip_result})
    except ValueError as e:
        flash(str(e))
        return back
    finally:
        tmpdir.cleanup()


@app.route("/pdf-utils/split", methods=["GET", "POST"])
def pdf_split():
    if request.method == "GET":
        return render_template("pdf/split.html")

    f = request.files.get("pdf")
    pages_per_file = int(request.form.get("pages_per_file", 1))
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_split"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)
    out_dir = Path(tmpdir.name) / "split"
    out_dir.mkdir()

    outputs = pdf_utils.split_pdf(in_path, out_dir, pages_per_file)
    items = as_items(outputs)
    default_base = f"{in_path.stem}_split"
    zip_result = make_zip(outputs, tmpdir, output_filename(request.form.get("filename", ""), default_base, "zip"))
    tmpdir.cleanup()
    return render_template("pdf/split.html", result={"files": items, "zip": zip_result})


@app.route("/pdf-utils/compress", methods=["GET", "POST"])
def pdf_compress():
    if request.method == "GET":
        return render_template("pdf/compress.html")

    f = request.files.get("pdf")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_compress"))

    mode = request.form.get("mode", "max")
    max_bytes = None
    if mode == "max":
        try:
            value = float(request.form.get("max_value", "").replace(",", "."))
        except ValueError:
            flash("Isi ukuran maksimal dengan angka.")
            return redirect(url_for("pdf_compress"))
        max_bytes = round(value * (1024 * 1024 if request.form.get("max_unit") == "MB" else 1024))
        if max_bytes < 10 * 1024:
            flash("Ukuran maksimal minimal 10 KB.")
            return redirect(url_for("pdf_compress"))

    data = f.read()
    try:
        compressed, reached = pdf_utils.compress_pdf(data, mode, max_bytes)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("pdf_compress"))

    tmpdir = tempfile.TemporaryDirectory()
    out_path = Path(tmpdir.name) / "compressed.pdf"
    out_path.write_bytes(compressed)
    saved = round(100 * (1 - len(compressed) / len(data))) if data else 0
    result = {
        "data_uri": to_data_uri(out_path),
        "filename": output_filename(request.form.get("filename", ""), f"{Path(f.filename).stem}_kompres", "pdf"),
        "before": human_size(len(data)),
        "after": human_size(len(compressed)),
        "saved": saved,
        "warning": None if reached else f"Belum sampai {human_size(max_bytes)}: isinya hampir semua teks atau gambarnya sudah kecil, jadi ini yang paling kecil yang bisa dicapai.",
        "unchanged": len(compressed) >= len(data),
    }
    tmpdir.cleanup()
    return render_template("pdf/compress.html", result=result)


@app.route("/pdf-utils/arrange")
def pdf_arrange():
    return render_template("pdf/arrange.html")


@app.route("/pdf-utils/arrange/load", methods=["POST"])
def pdf_arrange_load():
    """One uploaded PDF or image -> its page thumbnails plus a normalised PDF the browser keeps as a source."""
    from io import BytesIO
    from flask import jsonify

    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Pilih file PDF atau gambar."}), 400
    tmpdir = tempfile.TemporaryDirectory()
    try:
        path = Path(tmpdir.name) / ("source" + Path(f.filename).suffix.lower())
        f.save(path)
        if path.suffix != ".pdf":
            converted = Path(tmpdir.name) / "source.pdf"
            pdf_utils.merge_documents([path], converted)  # an image becomes one A4 page
            path = converted
        pages = []
        for image in pdf_utils.render_pages(path, dpi=60):  # PyMuPDF, so no poppler is needed
            buf = BytesIO()
            image.save(buf, "JPEG", quality=70)
            pages.append({"data_uri": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
        return jsonify({"name": f.filename, "pages": pages, "pdf_b64": base64.b64encode(path.read_bytes()).decode()})
    except Exception as e:
        return jsonify({"error": str(e) if isinstance(e, ValueError) else "File tidak bisa dibaca sebagai PDF atau gambar."}), 400
    finally:
        tmpdir.cleanup()


@app.route("/pdf-utils/arrange/build", methods=["POST"])
def pdf_arrange_build():
    from flask import jsonify

    payload = request.get_json(silent=True) or {}
    tmpdir = tempfile.TemporaryDirectory()
    try:
        sources = [base64.b64decode(item) for item in payload.get("sources", [])]
        stem = Path(str(payload.get("name") or "dokumen")).stem
        base = Path(output_filename(str(payload.get("filename") or ""), f"{stem}_diatur", "pdf")).stem
        out_dir = Path(tmpdir.name) / "out"
        out_dir.mkdir()
        max_kb = payload.get("max_kb")
        if max_kb is not None and (not isinstance(max_kb, int) or isinstance(max_kb, bool) or max_kb < 10):
            raise ValueError("Ukuran maksimal minimal 10 KB.")
        too_big: list = []
        outputs = pdf_utils.arrange_pages(sources, payload.get("layout", []), payload.get("cuts", []), out_dir, base,
                                          max_kb * 1024 if max_kb else None, too_big)
        zip_result = make_zip(outputs, tmpdir, f"{base}.zip") if len(outputs) > 1 else None
        warnings = [f"{name} masih {human_size(size)}, tidak bisa diperkecil sampai {human_size(max_kb * 1024)} (isinya hampir semua teks atau gambarnya sudah kecil)."
                    for name, size in too_big]
        return jsonify({"files": as_items(outputs), "zip": zip_result, "warnings": warnings})
    except (ValueError, TypeError, AttributeError) as e:
        return jsonify({"error": str(e)}), 400
    finally:
        tmpdir.cleanup()


@app.route("/pdf-utils/extract", methods=["GET", "POST"])
def pdf_extract():
    if request.method == "GET":
        return render_template("pdf/extract.html")

    if request.form.get("stage") == "confirm":
        pages_raw = request.form.get("pages", "")
        if not pages_raw.strip():
            flash("Isi nomor halaman yang mau diambil.")
            return redirect(url_for("pdf_extract"))

        tmpdir = tempfile.TemporaryDirectory()
        in_path = Path(tmpdir.name) / "source.pdf"
        in_path.write_bytes(base64.b64decode(request.form["pdf_data"]))
        out_path = Path(tmpdir.name) / "extracted.pdf"

        try:
            pdf_utils.extract_pages(in_path, out_path, parse_int_list(pages_raw))
        except ValueError as e:
            tmpdir.cleanup()
            flash(str(e))
            return redirect(url_for("pdf_extract"))

        source_stem = Path(request.form.get("pdf_name", "dokumen")).stem
        result = {
            "data_uri": to_data_uri(out_path),
            "filename": output_filename(request.form.get("filename", ""), f"{source_stem}_diambil", "pdf"),
        }
        tmpdir.cleanup()
        return render_template("pdf/extract.html", result=result)

    f = request.files.get("pdf")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_extract"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)

    if request.form.get("action") == "process":
        pages_raw = request.form.get("pages", "")
        if not pages_raw.strip():
            flash("Isi nomor halaman yang mau diambil.")
            tmpdir.cleanup()
            return redirect(url_for("pdf_extract"))
        out_path = Path(tmpdir.name) / "extracted.pdf"
        try:
            pdf_utils.extract_pages(in_path, out_path, parse_int_list(pages_raw))
        except ValueError as e:
            tmpdir.cleanup()
            flash(str(e))
            return redirect(url_for("pdf_extract"))
        result = {
            "data_uri": to_data_uri(out_path),
            "filename": output_filename(request.form.get("filename", ""), f"{in_path.stem}_diambil", "pdf"),
        }
        tmpdir.cleanup()
        return render_template("pdf/extract.html", result=result)

    pdf_b64 = base64.b64encode(in_path.read_bytes()).decode()
    try:
        pages = render_page_thumbnails(in_path, tmpdir)
    except Exception:
        tmpdir.cleanup()
        flash("Preview visual halaman tidak tersedia (butuh Poppler di server). Isi nomor halaman manual, lalu klik \"Ambil Langsung\".")
        return render_template("pdf/extract.html")

    tmpdir.cleanup()
    return render_template("pdf/extract.html", picker={"pdf_b64": pdf_b64, "pdf_name": f.filename, "pages": pages})


@app.route("/pdf-utils/extract-sections", methods=["GET", "POST"])
def pdf_extract_sections():
    if request.method == "GET":
        return render_template("pdf/extract_sections.html")

    f = request.files.get("pdf")
    sections_raw = request.form.get("sections", "")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_extract_sections"))

    try:
        sections = pdf_utils.parse_page_sections(sections_raw)
    except ValueError as e:
        flash(str(e))
        return redirect(url_for("pdf_extract_sections"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)

    seen_stems: dict[str, int] = {}
    outputs = []
    try:
        for label, page_numbers in sections:
            stem = slugify(label)
            seen_stems[stem] = seen_stems.get(stem, 0) + 1
            n = seen_stems[stem]
            unique_stem = stem if n == 1 else f"{stem}-{n}"
            out_path = Path(tmpdir.name) / f"{unique_stem}.pdf"
            pdf_utils.extract_pages(in_path, out_path, page_numbers)
            outputs.append(out_path)
    except ValueError as e:
        tmpdir.cleanup()
        flash(str(e))
        return redirect(url_for("pdf_extract_sections"))

    items = as_items(outputs)
    default_base = f"{in_path.stem}_bagian"
    zip_result = make_zip(outputs, tmpdir, output_filename(request.form.get("filename", ""), default_base, "zip"))
    tmpdir.cleanup()
    return render_template("pdf/extract_sections.html", result={"files": items, "zip": zip_result})


@app.route("/pdf-utils/rotate", methods=["GET", "POST"])
def pdf_rotate():
    if request.method == "GET":
        return render_template("pdf/rotate.html")

    if request.form.get("stage") == "confirm":
        rotate_raw = request.form.get("rotate", "")
        if not rotate_raw.strip():
            flash("Isi pasangan halaman:sudut yang mau diputar.")
            return redirect(url_for("pdf_rotate"))

        try:
            pairs = []
            for pair in rotate_raw.replace(",", " ").split():
                page_str, angle_str = pair.split(":")
                pairs.append((int(page_str), int(angle_str)))
        except ValueError:
            flash("Format harus 'halaman:sudut', contoh: 1:90 3:180")
            return redirect(url_for("pdf_rotate"))

        tmpdir = tempfile.TemporaryDirectory()
        in_path = Path(tmpdir.name) / "source.pdf"
        in_path.write_bytes(base64.b64decode(request.form["pdf_data"]))
        out_path = Path(tmpdir.name) / "rotated.pdf"

        try:
            pdf_utils.rotate_pages(in_path, out_path, pairs)
        except ValueError as e:
            tmpdir.cleanup()
            flash(str(e))
            return redirect(url_for("pdf_rotate"))

        source_stem = Path(request.form.get("pdf_name", "dokumen")).stem
        result = {
            "data_uri": to_data_uri(out_path),
            "filename": output_filename(request.form.get("filename", ""), f"{source_stem}_diputar", "pdf"),
        }
        tmpdir.cleanup()
        return render_template("pdf/rotate.html", result=result)

    f = request.files.get("pdf")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_rotate"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)

    if request.form.get("action") == "process":
        rotate_raw = request.form.get("rotate", "")
        if not rotate_raw.strip():
            flash("Isi pasangan halaman:sudut yang mau diputar.")
            tmpdir.cleanup()
            return redirect(url_for("pdf_rotate"))
        try:
            pairs = []
            for pair in rotate_raw.replace(",", " ").split():
                page_str, angle_str = pair.split(":")
                pairs.append((int(page_str), int(angle_str)))
        except ValueError:
            tmpdir.cleanup()
            flash("Format harus 'halaman:sudut', contoh: 1:90 3:180")
            return redirect(url_for("pdf_rotate"))
        out_path = Path(tmpdir.name) / "rotated.pdf"
        try:
            pdf_utils.rotate_pages(in_path, out_path, pairs)
        except ValueError as e:
            tmpdir.cleanup()
            flash(str(e))
            return redirect(url_for("pdf_rotate"))
        result = {
            "data_uri": to_data_uri(out_path),
            "filename": output_filename(request.form.get("filename", ""), f"{in_path.stem}_diputar", "pdf"),
        }
        tmpdir.cleanup()
        return render_template("pdf/rotate.html", result=result)

    pdf_b64 = base64.b64encode(in_path.read_bytes()).decode()
    try:
        pages = render_page_thumbnails(in_path, tmpdir)
    except Exception:
        tmpdir.cleanup()
        flash("Preview visual halaman tidak tersedia (butuh Poppler di server). Isi pasangan halaman:sudut manual, lalu klik \"Putar Langsung\".")
        return render_template("pdf/rotate.html")

    tmpdir.cleanup()
    return render_template("pdf/rotate.html", picker={"pdf_b64": pdf_b64, "pdf_name": f.filename, "pages": pages})


@app.route("/pdf-utils/delete", methods=["GET", "POST"])
def pdf_delete():
    if request.method == "GET":
        return render_template("pdf/delete.html")

    if request.form.get("stage") == "confirm":
        pages_raw = request.form.get("pages", "")
        if not pages_raw.strip():
            flash("Isi nomor halaman yang mau dihapus.")
            return redirect(url_for("pdf_delete"))

        tmpdir = tempfile.TemporaryDirectory()
        in_path = Path(tmpdir.name) / "source.pdf"
        in_path.write_bytes(base64.b64decode(request.form["pdf_data"]))
        out_path = Path(tmpdir.name) / "deleted.pdf"

        pdf_utils.delete_pages(in_path, out_path, parse_int_list(pages_raw))
        source_stem = Path(request.form.get("pdf_name", "dokumen")).stem
        result = {
            "data_uri": to_data_uri(out_path),
            "filename": output_filename(request.form.get("filename", ""), f"{source_stem}_dihapus", "pdf"),
        }
        tmpdir.cleanup()
        return render_template("pdf/delete.html", result=result)

    f = request.files.get("pdf")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_delete"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)

    if request.form.get("action") == "process":
        pages_raw = request.form.get("pages", "")
        if not pages_raw.strip():
            flash("Isi nomor halaman yang mau dihapus.")
            tmpdir.cleanup()
            return redirect(url_for("pdf_delete"))
        out_path = Path(tmpdir.name) / "deleted.pdf"
        pdf_utils.delete_pages(in_path, out_path, parse_int_list(pages_raw))
        result = {
            "data_uri": to_data_uri(out_path),
            "filename": output_filename(request.form.get("filename", ""), f"{in_path.stem}_dihapus", "pdf"),
        }
        tmpdir.cleanup()
        return render_template("pdf/delete.html", result=result)

    pdf_b64 = base64.b64encode(in_path.read_bytes()).decode()
    try:
        pages = render_page_thumbnails(in_path, tmpdir)
    except Exception:
        tmpdir.cleanup()
        flash("Preview visual halaman tidak tersedia (butuh Poppler di server). Isi nomor halaman manual, lalu klik \"Hapus Langsung\".")
        return render_template("pdf/delete.html")

    tmpdir.cleanup()
    return render_template("pdf/delete.html", picker={"pdf_b64": pdf_b64, "pdf_name": f.filename, "pages": pages})


@app.route("/pdf-utils/text", methods=["GET", "POST"])
def pdf_extract_text():
    if request.method == "GET":
        return render_template("pdf/text.html")

    f = request.files.get("pdf")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_extract_text"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)
    out_path = Path(tmpdir.name) / f"{in_path.stem}.txt"

    text = pdf_utils.extract_text(in_path, out_path)
    result = {
        "text": text,
        "data_uri": to_data_uri(out_path),
        "filename": output_filename(request.form.get("filename", ""), in_path.stem, "txt"),
    }
    tmpdir.cleanup()
    return render_template("pdf/text.html", result=result)


@app.route("/pdf-utils/info", methods=["GET", "POST"])
def pdf_info():
    if request.method == "GET":
        return render_template("pdf/info.html")

    f = request.files.get("pdf")
    if not f or not f.filename:
        flash("Pilih file PDF.")
        return redirect(url_for("pdf_info"))

    tmpdir = tempfile.TemporaryDirectory()
    in_path = Path(tmpdir.name) / f.filename
    f.save(in_path)
    info = pdf_utils.pdf_info(in_path)
    tmpdir.cleanup()
    return render_template("pdf/info.html", info=info, info_filename=f.filename)


@app.route("/pdf-utils/images-to-pdf", methods=["GET", "POST"])
def pdf_images_to_pdf():
    if request.method == "GET":
        return render_template("pdf/images_to_pdf.html")

    files = [f for f in request.files.getlist("images") if f.filename]
    if not files:
        flash("Pilih minimal 1 gambar.")
        return redirect(url_for("pdf_images_to_pdf"))
    max_kb_raw = request.form.get("max_kb", "").strip()
    if max_kb_raw and (not max_kb_raw.isdigit() or int(max_kb_raw) < 10):
        flash("Ukuran maks harus angka minimal 10 KB.")
        return redirect(url_for("pdf_images_to_pdf"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_names: dict[str, int] = {}
    paths = []
    for f in files:
        name = Path(f.filename).name
        seen_names[name] = seen_names.get(name, 0) + 1
        n = seen_names[name]
        stem, suffix = Path(name).stem, Path(name).suffix
        unique_name = name if n == 1 else f"{stem}-{n}{suffix}"
        p = Path(tmpdir.name) / unique_name
        f.save(p)
        paths.append(p)

    out_path = Path(tmpdir.name) / "images.pdf"
    pdf_utils.images_to_pdf(paths, out_path, int(max_kb_raw) if max_kb_raw else None)
    default_base = f"{Path(files[0].filename).stem}_ke-pdf"
    result = {
        "data_uri": to_data_uri(out_path),
        "filename": output_filename(request.form.get("filename", ""), default_base, "pdf"),
    }
    tmpdir.cleanup()
    return render_template("pdf/images_to_pdf.html", result=result)


@app.route("/pdf-utils/markdown-to-pdf", methods=["GET", "POST"])
def pdf_markdown_to_pdf():
    if request.method == "GET":
        return render_template("pdf/markdown_to_pdf.html")

    sources: list[tuple[str, str]] = []
    text = request.form.get("text", "").strip()
    if text:
        sources.append(("markdown", text))
    for f in request.files.getlist("files"):
        if f.filename:
            sources.append((Path(f.filename).stem, f.read().decode("utf-8", errors="replace")))
    if not sources:
        flash("Isi teks atau pilih minimal 1 file .md.")
        return redirect(url_for("pdf_markdown_to_pdf"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_names: dict[str, int] = {}
    outputs = []
    try:
        for stem, md_text in sources:
            stem = safe_filename(stem)
            seen_names[stem] = seen_names.get(stem, 0) + 1
            n = seen_names[stem]
            out_path = Path(tmpdir.name) / (f"{stem}.pdf" if n == 1 else f"{stem}-{n}.pdf")
            pdf_utils.markdown_to_pdf(md_text, out_path)
            outputs.append(out_path)

        if len(outputs) == 1:
            result = {
                "data_uri": to_data_uri(outputs[0]),
                "filename": output_filename(request.form.get("filename", ""), f"{sources[0][0]}_ke-pdf", "pdf"),
            }
        else:
            result = {
                "files": as_items(outputs),
                "zip": make_zip(outputs, tmpdir, output_filename(request.form.get("filename", ""), "markdown_ke-pdf", "zip")),
            }
    except RuntimeError as e:
        flash(str(e))
        return redirect(url_for("pdf_markdown_to_pdf"))
    finally:
        tmpdir.cleanup()
    return render_template("pdf/markdown_to_pdf.html", result=result)


@app.route("/pdf-utils/pdf-to-images", methods=["GET", "POST"])
def pdf_to_images():
    if request.method == "GET":
        return render_template("pdf/pdf_to_images.html")

    files = [f for f in request.files.getlist("pdfs") if f.filename]
    fmt = request.form.get("fmt", "PNG")
    dpi = int(request.form.get("dpi", 150))
    if not files:
        flash("Pilih minimal 1 file PDF.")
        return redirect(url_for("pdf_to_images"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_stems: dict[str, int] = {}
    in_paths = []
    for f in files:
        stem = Path(f.filename).stem
        seen_stems[stem] = seen_stems.get(stem, 0) + 1
        n = seen_stems[stem]
        unique_stem = stem if n == 1 else f"{stem}-{n}"
        in_path = Path(tmpdir.name) / f"{unique_stem}{Path(f.filename).suffix}"
        f.save(in_path)
        in_paths.append(in_path)

    out_dir = Path(tmpdir.name) / "images"
    out_dir.mkdir()

    outputs = []
    try:
        for in_path in in_paths:
            outputs.extend(pdf_utils.pdf_to_images(in_path, out_dir, fmt, dpi))
    except RuntimeError as e:
        tmpdir.cleanup()
        flash(str(e))
        return redirect(url_for("pdf_to_images"))

    items = as_items(outputs)
    default_base = f"{in_paths[0].stem}_pages" if len(in_paths) == 1 else "pdf_pages"
    zip_result = make_zip(outputs, tmpdir, output_filename(request.form.get("filename", ""), default_base, "zip"))
    tmpdir.cleanup()
    return render_template("pdf/pdf_to_images.html", result={"files": items, "zip": zip_result})


@app.route("/pdf-utils/pdf-to-word", methods=["GET", "POST"])
def pdf_to_word():
    if request.method == "GET":
        return render_template("pdf/pdf_to_word.html")

    files = [f for f in request.files.getlist("pdfs") if f.filename]
    if not files:
        flash("Pilih minimal 1 file PDF.")
        return redirect(url_for("pdf_to_word"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_stems: dict[str, int] = {}
    outputs = []
    try:
        for f in files:
            stem = Path(f.filename).stem
            seen_stems[stem] = seen_stems.get(stem, 0) + 1
            n = seen_stems[stem]
            unique_stem = stem if n == 1 else f"{stem}-{n}"
            in_path = Path(tmpdir.name) / f"{unique_stem}{Path(f.filename).suffix}"
            f.save(in_path)
            out_path = Path(tmpdir.name) / f"{unique_stem}.docx"
            pdf_utils.pdf_to_docx(in_path, out_path)
            outputs.append(out_path)
    except RuntimeError as e:
        tmpdir.cleanup()
        flash(str(e))
        return redirect(url_for("pdf_to_word"))

    items = as_items(outputs)
    custom_name = request.form.get("filename", "")
    if len(outputs) == 1:
        if custom_name.strip():
            items[0]["name"] = output_filename(custom_name, "", "docx")
        zip_result = None
    else:
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, "pdf-ke-word", "zip"))
    tmpdir.cleanup()
    return render_template("pdf/pdf_to_word.html", result={"files": items, "zip": zip_result})


@app.route("/pdf-utils/pdf-to-pdfa", methods=["GET", "POST"])
def pdf_to_pdfa():
    if request.method == "GET":
        return render_template("pdf/pdf_to_pdfa.html")

    files = [f for f in request.files.getlist("pdfs") if f.filename]
    language = request.form.get("language", "ind+eng")
    if not files:
        flash("Pilih minimal 1 file PDF.")
        return redirect(url_for("pdf_to_pdfa"))
    if not ocr_utils.ocr_available():
        flash("Tesseract/Ghostscript belum terinstall di server. Install: brew install tesseract tesseract-lang ghostscript")
        return redirect(url_for("pdf_to_pdfa"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_stems: dict[str, int] = {}
    outputs = []
    failed = []
    for f in files:
        stem = Path(f.filename).stem
        seen_stems[stem] = seen_stems.get(stem, 0) + 1
        n = seen_stems[stem]
        unique_stem = stem if n == 1 else f"{stem}-{n}"
        in_path = Path(tmpdir.name) / f"{unique_stem}{Path(f.filename).suffix}"
        f.save(in_path)
        out_path = Path(tmpdir.name) / f"{unique_stem}_pdfa.pdf"
        ok, error = ocr_utils.ocr_to_searchable_pdf(in_path, out_path, language)
        if ok:
            outputs.append(out_path)
        else:
            failed.append({"name": f.filename, "error": error})

    if not outputs:
        tmpdir.cleanup()
        flash("Semua file gagal dikonversi ke PDF/A. Cek pesan error di atas.")
        return redirect(url_for("pdf_to_pdfa"))

    items = as_items(outputs)
    custom_name = request.form.get("filename", "")
    if len(outputs) == 1 and not failed:
        if custom_name.strip():
            items[0]["name"] = output_filename(custom_name, "", "pdf")
        zip_result = None
    else:
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, "pdf-a", "zip"))
    tmpdir.cleanup()
    return render_template("pdf/pdf_to_pdfa.html", result={"files": items, "zip": zip_result, "failed": failed})


# ---------------- Remove background ----------------
@app.route("/remove-bg", methods=["GET"])
def remove_bg_page():
    formats = remove_bg_utils.supported_extensions(writable=True)
    return render_template("remove_bg.html", formats=formats)


@app.route("/remove-bg/process", methods=["POST"])
def remove_bg_process():
    from flask import jsonify
    from io import BytesIO
    from PIL import Image

    payload = request.get_json(force=True)
    try:
        with Image.open(BytesIO(base64.b64decode(payload["data"]))) as opened:
            image = opened.convert("RGBA")
        # target null = transparent: only PNG keeps the alpha, so it overrides the requested format.
        target = tuple(payload["target"]) if payload["target"] is not None else None
        extension = "PNG" if target is None else payload["format"]
        image_format = "PNG" if extension == "PNG" else remove_bg_utils.format_for_extension(extension)
        result = remove_bg_utils.replace_background(image, tuple(payload["source"]), target, int(payload["tolerance"]))
        data = remove_bg_utils.encode_image(result, image_format, target or (255, 255, 255))
        suffix = ".png" if extension == "PNG" else extension
        return jsonify({
            "data": base64.b64encode(data).decode(),
            "extension": suffix,
            "mime": Image.MIME.get(image_format, "application/octet-stream"),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# ---------------- Text to spreadsheet ----------------
@app.route("/text-to-spreadsheet", methods=["GET", "POST"])
def text_to_spreadsheet_page():
    if request.method == "GET":
        return render_template("text_to_spreadsheet.html")

    raw_text = request.form.get("raw_text", "")
    records = text_to_spreadsheet.parse_records(raw_text)
    if not records:
        flash("Tidak ada transaksi yang bisa diparse dari teks tersebut.")
        return redirect(url_for("text_to_spreadsheet_page"))

    tmpdir = tempfile.TemporaryDirectory()
    csv_path = Path(tmpdir.name) / "transaksi.csv"
    xlsx_path = Path(tmpdir.name) / "transaksi.xlsx"
    text_to_spreadsheet.export_csv(records, csv_path)

    custom_name = request.form.get("filename", "")
    result = {
        "records": records,
        "csv_data_uri": to_data_uri(csv_path),
        "csv_filename": output_filename(custom_name, "transaksi", "csv"),
        "xlsx_data_uri": None,
        "xlsx_filename": output_filename(custom_name, "transaksi", "xlsx"),
    }
    try:
        text_to_spreadsheet.export_xlsx(records, xlsx_path)
        result["xlsx_data_uri"] = to_data_uri(xlsx_path)
    except RuntimeError as e:
        flash(str(e))

    tmpdir.cleanup()
    return render_template("text_to_spreadsheet.html", result=result)


# ---------------- Webm to mp4 ----------------
@app.route("/webm-to-mp4")
def webm_to_mp4_page():
    # The old link stays alive; webm -> mp4 is now part of Video Converter
    return redirect(url_for("video_converter_page"))


# ---------------- Video converter ----------------
@app.route("/video-converter", methods=["GET", "POST"])
def video_converter_page():
    if request.method == "GET":
        return render_template("video_converter.html", formats=video_converter.SUPPORTED_TARGET_FORMATS)

    files = [f for f in request.files.getlist("videos") if f.filename]
    target_format = request.form.get("target_format", "mp4").strip().lower()
    if not files:
        flash("Pilih minimal 1 file video.")
        return redirect(url_for("video_converter_page"))
    if not video_converter.ffmpeg_available():
        flash("ffmpeg tidak ditemukan di server. Install dulu (mis. brew install ffmpeg).")
        return redirect(url_for("video_converter_page"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_stems: dict[str, int] = {}
    outputs = []
    failed = []
    for f in files:
        stem = Path(f.filename).stem
        seen_stems[stem] = seen_stems.get(stem, 0) + 1
        n = seen_stems[stem]
        unique_stem = stem if n == 1 else f"{stem}-{n}"
        in_path = Path(tmpdir.name) / f"{unique_stem}{Path(f.filename).suffix}"
        f.save(in_path)
        out_path = Path(tmpdir.name) / f"{unique_stem}.{target_format}"
        ok, error = video_converter.convert_video(in_path, out_path, target_format)
        if ok:
            outputs.append(out_path)
        else:
            failed.append({"name": f.filename, "error": error})

    if not outputs:
        tmpdir.cleanup()
        flash("Semua file gagal dikonversi. Cek format file & pesan error di atas.")
        return redirect(url_for("video_converter_page"))

    items = as_items(outputs)
    custom_name = request.form.get("filename", "")
    if len(outputs) == 1 and not failed:
        if custom_name.strip():
            items[0]["name"] = output_filename(custom_name, "", target_format)
        zip_result = None
    else:
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, f"video-ke-{target_format}", "zip"))
    tmpdir.cleanup()
    return render_template(
        "video_converter.html",
        formats=video_converter.SUPPORTED_TARGET_FORMATS,
        result={"files": items, "zip": zip_result, "failed": failed},
    )


# ---------------- OCR ----------------
@app.route("/ocr", methods=["GET", "POST"])
def ocr_page():
    if request.method == "GET":
        return render_template("ocr.html")

    files = [f for f in request.files.getlist("files") if f.filename]
    language = request.form.get("language", "ind+eng")
    if not files:
        flash("Pilih minimal 1 file (PDF atau gambar hasil scan/foto).")
        return redirect(url_for("ocr_page"))
    if not ocr_utils.ocr_available():
        flash("Tesseract/Ghostscript belum terinstall di server. Install: brew install tesseract tesseract-lang ghostscript")
        return redirect(url_for("ocr_page"))

    tmpdir = tempfile.TemporaryDirectory()
    seen_stems: dict[str, int] = {}
    outputs = []
    failed = []
    for f in files:
        stem = Path(f.filename).stem
        seen_stems[stem] = seen_stems.get(stem, 0) + 1
        n = seen_stems[stem]
        unique_stem = stem if n == 1 else f"{stem}-{n}"
        in_path = Path(tmpdir.name) / f"{unique_stem}{Path(f.filename).suffix}"
        f.save(in_path)

        if in_path.suffix.lower() != ".pdf":
            normalized_path = Path(tmpdir.name) / f"{unique_stem}_normalized.pdf"
            pdf_utils.images_to_pdf([in_path], normalized_path)
            in_path = normalized_path

        out_path = Path(tmpdir.name) / f"{unique_stem}_ocr.pdf"
        ok, error = ocr_utils.ocr_to_searchable_pdf(in_path, out_path, language)
        if ok:
            outputs.append(out_path)
        else:
            failed.append({"name": f.filename, "error": error})

    if not outputs:
        tmpdir.cleanup()
        flash("Semua file gagal di-OCR. Cek format file & pesan error di atas.")
        return redirect(url_for("ocr_page"))

    items = as_items(outputs)
    custom_name = request.form.get("filename", "")
    if len(outputs) == 1 and not failed:
        if custom_name.strip():
            items[0]["name"] = output_filename(custom_name, "", "pdf")
        zip_result = None
    else:
        zip_result = make_zip(outputs, tmpdir, output_filename(custom_name, "hasil-ocr", "zip"))
    tmpdir.cleanup()
    return render_template("ocr.html", result={"files": items, "zip": zip_result, "failed": failed})


# ---------------- Google Drive bulk downloader ----------------
@app.route("/drive-downloader", methods=["GET", "POST"])
def drive_downloader_page():
    if request.method == "GET":
        return render_template("drive_downloader.html")

    pasted_html = request.form.get("pasted_html", "")
    links = drive_downloader.extract_links(pasted_html)
    if not links:
        flash("Tidak ada link Google Drive yang terdeteksi dari teks yang di-paste.")
        return redirect(url_for("drive_downloader_page"))

    tmpdir = tempfile.TemporaryDirectory()
    results = drive_downloader.download_all(links, Path(tmpdir.name))

    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    for r in ok:
        r["size_h"] = human_size(r["size"])

    zip_result = None
    if ok:
        zip_result = make_zip(
            [r["path"] for r in ok], tmpdir,
            output_filename(request.form.get("filename", ""), "drive_files", "zip"),
        )
    tmpdir.cleanup()
    return render_template("drive_downloader.html", result={"ok": ok, "failed": failed, "zip": zip_result})


# ---------------- Flutter build cleanup ----------------
@app.route("/flutter-cleanup/browse")
def flutter_cleanup_browse():
    from flask import jsonify

    raw = request.args.get("path", "").strip()
    try:
        current = Path(raw).expanduser().resolve() if raw else Path.home()
        if not current.is_dir():
            current = Path.home()
    except OSError:
        current = Path.home()

    try:
        dirs = flutter_cleanup.list_subdirs(current)
    except OSError:
        dirs = []

    parent = current.parent
    return jsonify({
        "path": str(current),
        "parent": str(parent) if parent != current else None,
        "dirs": [{"name": d.name, "path": str(d)} for d in dirs],
    })


@app.route("/flutter-cleanup", methods=["GET", "POST"])
def flutter_cleanup_page():
    if request.method == "GET":
        return render_template("flutter_cleanup.html", root=str(Path.home() / "Data"))

    root_raw = request.form.get("root", "").strip()
    try:
        root = Path(root_raw).expanduser().resolve()
        if not root.is_dir():
            raise ValueError("Folder tidak ditemukan.")
    except (ValueError, OSError):
        flash("Path folder tidak valid.")
        return redirect(url_for("flutter_cleanup_page"))

    if request.form.get("stage") == "confirm":
        by_project: dict[str, list[str]] = {}
        for item in request.form.getlist("artifact"):
            proj_str, _, relpath = item.partition("|")
            if proj_str and relpath:
                by_project.setdefault(proj_str, []).append(relpath)

        if not by_project:
            flash("Tidak ada artefak yang dipilih untuk dibersihkan.")
            return redirect(url_for("flutter_cleanup_page"))

        cleaned = []
        total_freed = 0
        for proj_str, relpaths in by_project.items():
            outcome = flutter_cleanup.clean_project(Path(proj_str), relpaths)
            total_freed += outcome["freed_bytes"]
            cleaned.append({"name": Path(proj_str).name, **outcome})
        result = {"cleaned": cleaned, "total_freed": human_size(total_freed)}
        return render_template("flutter_cleanup.html", root=str(root), result=result)

    projects = flutter_cleanup.scan_root(root)
    if not projects:
        flash("Tidak ada proyek Flutter dengan artefak build ditemukan di folder itu.")
        return redirect(url_for("flutter_cleanup_page"))

    for p in projects:
        p["total_size_h"] = human_size(p["total_size"])
        for a in p["artifacts"]:
            a["size_h"] = human_size(a["size"])
    grand_total = human_size(sum(p["total_size"] for p in projects))
    return render_template(
        "flutter_cleanup.html",
        root=str(root),
        preview={"projects": projects, "grand_total": grand_total},
    )


# ---------------- Flutter package cache cleanup ----------------
def parse_root_dir(raw: str) -> Path | None:
    try:
        root = Path(raw.strip()).expanduser().resolve()
        return root if root.is_dir() else None
    except (ValueError, OSError):
        return None


def default_cache_root() -> Path:
    work = Path.home() / "Data" / "Projects" / "Work"
    return work if work.is_dir() else Path.home() / "Data"


def cache_summary_view() -> dict:
    summary = flutter_cache_cleanup.cache_summary()
    summary["total_size_h"] = human_size(summary["total_size"])
    for section in summary["sections"]:
        section["size_h"] = human_size(section["size"])
    return summary


def gc_preview_view(gc: dict, unregistered: list[Path]) -> dict:
    hosted = [
        {"name": name, "count": len(versions), "versions": ", ".join(sorted(versions))}
        for name, versions in gc["hosted"].items()
    ]
    hosted.sort(key=lambda h: (-h["count"], h["name"]))
    git_checkouts = [
        {"name": name, "count": len(shas), "shas": ", ".join(sorted(shas))}
        for name, shas in gc["git_checkouts"].items()
    ]
    git_checkouts.sort(key=lambda g: (-g["count"], g["name"]))
    return {
        "recover": gc["recover"],
        "total_size_h": human_size(gc.get("total_bytes", 0)),
        "entry_count": len(gc["entries"]),
        "hosted": hosted,
        "hosted_version_count": sum(h["count"] for h in hosted),
        "git_checkouts": git_checkouts,
        "git_checkout_count": sum(g["count"] for g in git_checkouts),
        "git_mirrors": gc["git_mirrors"],
        "git_mirror_count": gc.get("git_mirror_count", len(gc["git_mirrors"])),
        "hash_files": gc.get("hash_files", 0),
        "hosted_meta_files": gc.get("hosted_meta_files", 0),
        "largest_hosted": [
            {"name": h["name"], "size_h": human_size(h["size"])} for h in gc.get("largest_hosted", [])
        ],
        "active_projects": gc["active_projects"],
        "unregistered": [str(p) for p in unregistered],
    }


@app.route("/flutter-cache-cleanup", methods=["GET", "POST"])
def flutter_cache_cleanup_page():
    if request.method == "GET":
        return render_template(
            "flutter_cache_cleanup.html",
            root=str(default_cache_root()),
            cache_path=flutter_cache_cleanup.pub_cache_dir(),
        )

    root = parse_root_dir(request.form.get("root", ""))
    if root is None:
        flash("Path folder tidak valid.")
        return redirect(url_for("flutter_cache_cleanup_page"))

    confirming = request.form.get("stage") == "confirm"
    gc = flutter_cache_cleanup.preview_gc(with_sizes=not confirming)
    if not gc["ok"]:
        flash(f"Gagal membaca pratinjau gc: {gc['error']}")
        return redirect(url_for("flutter_cache_cleanup_page"))

    projects = flutter_cache_cleanup.list_projects(root)
    unregistered = flutter_cache_cleanup.find_unregistered(projects, gc["active_projects"])

    if confirming:
        if unregistered and not request.form.get("force_unregistered"):
            flash("Masih ada proyek yang belum terdaftar, hapus dibatalkan.")
            return redirect(url_for("flutter_cache_cleanup_page"))
        if not request.form.get("understand"):
            flash("Centang konfirmasi dulu sebelum menghapus.")
            return redirect(url_for("flutter_cache_cleanup_page"))

        outcome = flutter_cache_cleanup.run_gc(collect_recent=bool(request.form.get("collect_recent")))
        if not outcome["ok"]:
            flash(f"Gagal menjalankan gc: {outcome['error']}")
            return redirect(url_for("flutter_cache_cleanup_page"))
        result = {
            "freed": human_size(outcome["freed"]),
            "before": human_size(outcome["before"]),
            "after": human_size(outcome["after"]),
        }
        return render_template(
            "flutter_cache_cleanup.html",
            root=str(root),
            cache_path=flutter_cache_cleanup.pub_cache_dir(),
            result=result,
        )

    return render_template(
        "flutter_cache_cleanup.html",
        root=str(root),
        cache_path=flutter_cache_cleanup.pub_cache_dir(),
        preview=gc_preview_view(gc, unregistered),
        project_count=len(projects),
    )


@app.route("/flutter-cache-cleanup/summary")
def flutter_cache_cleanup_summary():
    # Split from the page: `du` over ~/.pub-cache can take seconds, so it loads after the page opens
    return render_template("_cache_summary.html", summary=cache_summary_view())


@app.route("/flutter-cache-cleanup/register", methods=["POST"])
def flutter_cache_cleanup_register():
    from flask import jsonify

    root = parse_root_dir(request.form.get("root", ""))
    if root is None:
        return jsonify({"error": "Path folder tidak valid."}), 400

    projects = flutter_cache_cleanup.list_projects(root)
    if not projects:
        return jsonify({"error": "Tidak ada proyek Flutter/Dart di folder itu."}), 400

    started = flutter_cache_cleanup.start_registration(projects, bool(request.form.get("allow_download")))
    if not started:
        return jsonify({"error": "Pendaftaran lain masih berjalan."}), 409
    return jsonify({"started": True, "total": len(projects)})


@app.route("/flutter-cache-cleanup/register/status")
def flutter_cache_cleanup_register_status():
    from flask import jsonify

    return jsonify(flutter_cache_cleanup.registration_status())


# ---------------- Homebrew update and Build & Deploy (local only) ----------------
LOCAL_ONLY_ENDPOINTS = (
    "brew_page", "brew_run", "brew_status",
    "release_page", "release_projects", "release_credentials", "release_credentials_delete", "release_folder", "release_start", "release_status", "release_cancel",
    "api.result_get", "api.result_delete",  # generated files, possibly personal documents
    "watermark_page",  # ID photos: they may only be sent to this machine, never to a remote host
)


@app.before_request
def _brew_local_only():
    # These run commands on this machine or handle personal documents. remote_addr alone is not enough (other web pages in the browser also come from
    # loopback), so Host must be localhost and Origin, when present, must equal Host.
    if request.endpoint not in LOCAL_ONLY_ENDPOINTS:
        return None
    try:
        ip = ipaddress.ip_address(request.remote_addr or "")
        local = (ip.ipv4_mapped or ip).is_loopback if ip.version == 6 else ip.is_loopback
    except ValueError:
        local = False
    # In the container every request arrives from the VM gateway, so the address cannot tell local from remote there;
    # the guarantee is then the compose port bound to 127.0.0.1, and the Host/Origin checks below still apply.
    local = local or os.environ.get("BIMBIM_CONTAINER") == "1"
    host = urlsplit("//" + request.host).hostname
    origin = request.headers.get("Origin")
    if not local or host not in ("localhost", "127.0.0.1", "::1") or (origin and urlsplit(origin).netloc != request.host):
        return Response("Hanya bisa dari komputer ini.", status=403)


@app.before_request
def _host_agent_guard():
    """Only active in host_agent.py (app.config["HOST_AGENT"]): host tools only, and only with the per-start token."""
    if not app.config.get("HOST_AGENT"):
        return None
    if request.endpoint not in registry.host_endpoints():
        return Response("Bukan tool host.", status=404)
    token = os.environ.get("HOST_AGENT_TOKEN", "")
    if not token or not hmac.compare_digest(request.headers.get("X-Bimbim-Token", ""), token):
        return Response("Token agen salah.", status=403)
    return None


@app.before_request
def _forward_host_tools():
    """In the container, the tools that need the Mac are answered by the host agent (host_agent.py), not here."""
    agent_url = os.environ.get("HOST_AGENT_URL")
    if not agent_url or request.endpoint not in registry.host_endpoints():
        return None
    import requests

    port = urlsplit(agent_url).port
    headers = {"X-Bimbim-Token": os.environ.get("HOST_AGENT_TOKEN", ""), "Host": f"127.0.0.1:{port}"}
    if request.headers.get("Content-Type"):
        headers["Content-Type"] = request.headers["Content-Type"]
    if request.headers.get("Origin"):
        headers["Origin"] = f"http://127.0.0.1:{port}"  # the agent compares Origin with its own Host
    try:
        reply = requests.request(request.method, agent_url.rstrip("/") + request.full_path.rstrip("?"), data=request.get_data(),
                                 headers=headers, timeout=(3, 900), allow_redirects=False)
    except requests.RequestException:
        return Response("Agen host tidak menjawab. Tool ini butuh agen di Mac Anda: jalankan ./start.sh --host-tools.", status=503)
    out = Response(reply.content, status=reply.status_code, content_type=reply.headers.get("Content-Type", "text/html"))
    if reply.headers.get("Location"):
        out.headers["Location"] = reply.headers["Location"]
    return out


@app.route("/brew")
def brew_page():
    return render_template("brew_update.html", brew=brew_update.find_brew(), steps=[t for t, _ in brew_update.STEPS])


@app.route("/brew/run", methods=["POST"])
def brew_run():
    from flask import jsonify

    brew = brew_update.find_brew()
    if not brew:
        return jsonify({"error": "Homebrew tidak ditemukan di komputer ini."}), 400
    if not brew_update.start_update(brew):
        return jsonify({"error": "Update masih berjalan."}), 409
    return jsonify({"started": True})


@app.route("/brew/status")
def brew_status():
    from flask import jsonify

    return jsonify(brew_update.status(request.args.get("since", 0, type=int)))


# ---------------- Build & Deploy Flutter ----------------
def _release_platform() -> str:
    platform = request.args.get("platform", "ios")
    return platform if platform in app_release.PLATFORMS else "ios"


@app.route("/release")
def release_page():
    platform = _release_platform()
    root, root_missing = app_release.get_root()
    return render_template(
        "release.html", platform=platform, platforms=app_release.PLATFORMS, root=str(root), root_missing=root_missing,
        creds=app_release.cred_status() if platform == "ios" else None, history=app_release.history(),
        status_labels=app_release.STATUS_LABELS,
    )


@app.route("/release/projects")
def release_projects():
    # Loaded after the page opens: walking the projects folder takes seconds.
    platform = _release_platform()
    root, root_missing = app_release.get_root()
    projects = [] if root_missing else app_release.scan(root, platform, refresh=request.args.get("refresh") == "1")
    return render_template("_release_projects.html", platform=platform, platforms=app_release.PLATFORMS,
                           root=str(root), projects=projects)


@app.route("/release/credentials", methods=["POST"])
def release_credentials():
    from flask import jsonify

    try:
        app_release.cred_save(request.form.get("key_id", ""), request.form.get("issuer_id", ""))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"ok": True, **app_release.cred_status()})


@app.route("/release/credentials/delete", methods=["POST"])
def release_credentials_delete():
    from flask import jsonify

    app_release.cred_clear()
    return jsonify({"ok": True})


@app.route("/release/folder", methods=["POST"])
def release_folder():
    from flask import jsonify

    root = parse_root_dir(request.form.get("path", ""))
    if root is None:
        return jsonify({"error": "Folder tidak ditemukan."}), 400
    app_release.save_root(root)
    return jsonify({"ok": True})


@app.route("/release/start", methods=["POST"])
def release_start():
    from flask import jsonify

    f = request.form
    try:
        job = app_release.prepare(
            f.get("platform", ""), app_release.get_root()[0], f.get("path", ""), f.get("mode", ""), f.get("clean", "auto"),
            f.get("deep") == "1", f.get("version", "").strip(), f.get("build", "").strip(), f.get("allow_plist") == "1",
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    if not app_release.start(job):
        return jsonify({"error": "Masih ada proses yang berjalan."}), 409
    return jsonify({"started": True})


@app.route("/release/status")
def release_status():
    from flask import jsonify

    return jsonify(app_release.status(request.args.get("since", 0, type=int)))


@app.route("/release/cancel", methods=["POST"])
def release_cancel():
    from flask import jsonify

    return jsonify({"cancelled": app_release.cancel()})


if __name__ == "__main__":
    import os
    # No auto-reloader: it would restart the server (and kill a running build) whenever a .py file changes.
    app.run(debug=True, use_reloader=False, port=int(os.environ.get("PORT", 5050)))
