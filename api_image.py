"""JSON API for the image tools of the new UI. Each route wraps the same tools/ function as the page it replaces."""
from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path

from flask import Blueprint, jsonify, request
from PIL import Image, ImageOps, UnidentifiedImageError

from api import error, store_file
from api_helpers import Problem, convert_each
from tools import image_converter, remove_bg_utils, watermark
from tools.naming import human_size, output_filename, safe_filename

api_image_bp = Blueprint("api_image", __name__, url_prefix="/api/image")

MIMES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "TIFF": "image/tiff", "BMP": "image/bmp", "GIF": "image/gif"}


@api_image_bp.errorhandler(Problem)
def _problem(e: Problem):
    return error(str(e), e.status)


def _int(field: str, low: int, high: int, label: str):
    """A whole number from the form, or None when it is empty."""
    raw = request.form.get(field, "").strip()
    if not raw:
        return None
    if not re.fullmatch(r"[0-9]{1,9}", raw) or not low <= int(raw) <= high:
        raise Problem(f"{label} harus angka {low}-{high}.")
    return int(raw)


@api_image_bp.post("/convert")
def convert():
    target = request.form.get("target", "jpg").lower()
    if target != "keep" and target not in image_converter.FORMAT_MAP:
        raise Problem("Format tujuan tidak dikenal.")
    max_kb = _int("max_kb", 10, 1_000_000, "Ukuran maksimal (KB)")
    quality = _int("quality", 1, 100, "Kualitas")
    max_side = _int("max_side", 50, 20_000, "Sisi terpanjang (px)")
    before = after = 0
    too_big = []

    def one(f, _workdir):
        nonlocal before, after
        ext = Path(f.filename).suffix.lower().lstrip(".") if target == "keep" else target
        if ext not in image_converter.FORMAT_MAP:
            raise Problem(f"Format .{ext} belum didukung. Pilih format tujuan lain.")
        fmt = image_converter.FORMAT_MAP[ext]
        data = f.read()
        try:
            out = image_converter.convert_image(BytesIO(data), fmt, max_kb * 1024 if max_kb else None, quality, max_side)
        except UnidentifiedImageError as e:
            raise Problem("Bukan gambar yang bisa dibaca.") from e
        except (OSError, ValueError, Image.DecompressionBombError) as e:
            raise Problem(f"Gagal diproses ({e}).") from e
        before += len(data)
        after += len(out)
        if max_kb and len(out) > max_kb * 1024:
            too_big.append(f"{f.filename} masih {human_size(len(out))}")
        return out, f".{ext}", MIMES[fmt]

    result = convert_each(one, "gambar")
    result["beforeLabel"], result["afterLabel"] = human_size(before), human_size(after)
    result["warning"] = f"Belum sampai {max_kb}KB: {', '.join(too_big)}." if too_big else None
    return jsonify(result)


def _color(field: str):
    raw = request.form.get(field, "")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", raw):
        raise Problem("Warna tidak valid.")
    return tuple(int(raw[i:i + 2], 16) for i in (1, 3, 5))


@api_image_bp.post("/replace-background")
def replace_background():
    f = request.files.get("image")
    if not f or not f.filename:
        raise Problem("Pilih gambar.")
    source = _color("source")
    target = _color("target") if request.form.get("target") else None  # no target = transparent
    tolerance = _int("tolerance", 0, 100, "Toleransi")
    ext = request.form.get("format", "png").lower() if target else "png"  # only PNG keeps the transparency everywhere
    if ext not in image_converter.FORMAT_MAP:
        raise Problem("Format hasil tidak dikenal.")
    fmt = image_converter.FORMAT_MAP[ext]
    try:
        with Image.open(BytesIO(f.read())) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGBA")  # the browser preview is turned upright as well
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise Problem("Bukan gambar yang bisa dibaca.") from e
    result = remove_bg_utils.replace_background(image, source, target, tolerance or 0)
    data = remove_bg_utils.encode_image(result, fmt, target or (255, 255, 255))
    name = output_filename(request.form.get("filename", ""), f"{safe_filename(Path(f.filename).stem)}_{'ganti' if target else 'tanpa'}-latar", ext)
    return jsonify({"files": [store_file(data, name, MIMES[fmt])]})


@api_image_bp.get("/watermark-variables")
def watermark_variables():
    example = watermark.variable_values("ktp-budi")
    return jsonify([{"token": f"{{{k}}}", "label": label, "example": example[k]} for k, label in watermark.VARIABLES.items()])


@api_image_bp.post("/watermark")
def stamp():
    if len([f for f in request.files.getlist("files") if f.filename]) > watermark.MAX_FILES:
        raise Problem(f"Maksimal {watermark.MAX_FILES} file sekali proses.")
    text, layout = request.form.get("text", ""), request.form.get("layout", "tiled")
    if layout not in watermark.LAYOUTS:
        raise Problem("Posisi watermark tidak dikenal.")
    size = _int("size", 2, 15, "Ukuran teks") or 5
    opacity = _int("opacity", 5, 100, "Kejelasan") or 45
    try:
        watermark.render_text(text, "contoh")  # fail early on an empty, too long or unknown-variable text
    except ValueError as e:
        raise Problem(str(e)) from e

    def one(f, _workdir):
        try:
            data, ext = watermark.stamp_file(f.read(), watermark.render_text(text, Path(f.filename).stem), layout, size, opacity)
        except (ValueError, Image.DecompressionBombError) as e:
            raise Problem(str(e)) from e
        return data, f".{ext}", "application/pdf" if ext == "pdf" else MIMES[image_converter.FORMAT_MAP[ext]]

    return jsonify(convert_each(one, "watermark"))
