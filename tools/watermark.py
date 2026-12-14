"""Stamp a text watermark (e.g. who a copy of an ID is for) onto images and PDFs.

The text is white with a thin dark outline, so it stays readable on both light and dark parts of a photo.
One layer builder serves images (Pillow) and PDFs (PyMuPDF overlays the layer as an image on each page).
"""
from __future__ import annotations

import io
import math
import re
from datetime import datetime

import fitz
from PIL import Image, ImageDraw, ImageFont, ImageOps

from tools.envelope_label import load_font

LAYOUTS = ("tiled", "bottom", "center")
MAX_FILES = 20
MAX_TEXT = 120
MAX_LINES = 4
MAX_PIXELS = 60_000_000
MAX_PDF_PAGES = 200
ANGLE = 30  # degrees, counter-clockwise, for tiled and center
MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]  # shown to the user, so Indonesian
IMAGE_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


VARIABLES = {"date": "tanggal hari ini", "time": "jam sekarang", "file": "nama file (tanpa .jpg/.pdf)"}  # shown to the user


def variable_values(file_stem: str = "", now: datetime | None = None) -> dict[str, str]:
    now = now or datetime.now()
    return {"date": f"{now.day} {MONTHS[now.month - 1]} {now.year}", "time": f"{now:%H:%M}", "file": file_stem}


def render_text(text: str, file_stem: str = "", now: datetime | None = None) -> str:
    """The text to stamp: `{date}`, `{time}` and `{file}` filled in, whitespace tidied. Unknown `{names}` are an error."""
    values = variable_values(file_stem, now)
    unknown = sorted({m for m in re.findall(r"\{(\w+)\}", text) if m not in values})
    if unknown:
        raise ValueError(f"Variabel {{{unknown[0]}}} tidak dikenal. Yang tersedia: " + ", ".join(f"{{{k}}}" for k in VARIABLES) + ".")
    filled = re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)], text)
    lines = [" ".join(line.split()) for line in filled.splitlines()]
    text = "\n".join(line for line in lines if line)  # Enter in the form means a new line
    if not text:
        raise ValueError("Isi teks watermark dulu.")
    if len(text) > MAX_TEXT:
        raise ValueError(f"Teks watermark maksimal {MAX_TEXT} karakter.")
    if text.count("\n") >= MAX_LINES:
        raise ValueError(f"Teks watermark maksimal {MAX_LINES} baris.")
    return text


def _font(size: int):
    font = load_font(size)
    if isinstance(font, ImageFont.FreeTypeFont):
        return font
    try:
        return ImageFont.load_default(size)  # Pillow >= 10.1 with FreeType gives a scalable font
    except (TypeError, OSError):
        return font


def _draw_text(layer: Image.Image, xy: tuple[int, int], text: str, font, alpha: int) -> None:
    ImageDraw.Draw(layer).text(xy, text, font=font, fill=(255, 255, 255, alpha), align="center",
                               stroke_width=max(1, round(font.size / 14)) if hasattr(font, "size") else 1,
                               stroke_fill=(0, 0, 0, alpha))


def _fit(text: str, size: int, max_width: int):
    """The font at `size`, shrunk until the text fits `max_width` (a long text must not run off the edge)."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    while True:
        font = _font(size)
        left, top, right, bottom = probe.multiline_textbbox((0, 0), text, font=font, align="center")
        if right - left <= max_width or size <= 10:
            return font, math.ceil(right - left), math.ceil(bottom - top)
        size = max(10, int(size * 0.9))


def make_layer(size: tuple[int, int], text: str, layout: str, size_pct: int, opacity: int) -> Image.Image:
    """A transparent RGBA layer of `size` with the text laid out as `layout`.

    `size_pct` is the text height as a percentage of the width; `opacity` is 0-100.
    """
    if layout not in LAYOUTS:
        raise ValueError("Posisi watermark tidak dikenal.")
    w, h = size
    alpha = round(255 * opacity / 100)
    px = max(10, round(w * size_pct / 100))

    if layout == "bottom":
        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        font, tw, th = _fit(text, px, round(w * 0.95))
        _draw_text(layer, ((w - tw) // 2, h - th - round(px * 0.8)), text, font, alpha)
        return layer

    d = math.ceil(math.hypot(w, h))  # big enough that the rotated square still covers the whole image
    canvas = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    font, tw, th = _fit(text, px, round(d * 0.9))
    if layout == "center":
        _draw_text(canvas, ((d - tw) // 2, (d - th) // 2), text, font, alpha)
    else:
        step_x, step_y = tw + px * 2, th + px * 3
        for row, y in enumerate(range(-step_y, d + step_y, step_y)):
            for x in range(-step_x + (row % 2) * step_x // 2, d + step_x, step_x):
                _draw_text(canvas, (x, y), text, font, alpha)
    canvas = canvas.rotate(ANGLE, resample=Image.BICUBIC)
    left, top = (d - w) // 2, (d - h) // 2
    return canvas.crop((left, top, left + w, top + h))


def stamp_image(data: bytes, text: str, layout: str, size_pct: int, opacity: int) -> tuple[bytes, str]:
    """Stamp one image; returns (bytes, extension). The format stays the same; EXIF (incl. GPS) is dropped."""
    im = Image.open(io.BytesIO(data))
    fmt = im.format
    if fmt not in IMAGE_FORMATS:
        raise ValueError("Format gambar belum didukung (pakai JPG, PNG, atau WEBP).")
    if im.width * im.height > MAX_PIXELS:
        raise ValueError(f"Gambar terlalu besar (maksimal {MAX_PIXELS // 1_000_000} megapiksel).")
    im = ImageOps.exif_transpose(im).convert("RGBA")  # phone photos are stored rotated plus an EXIF flag
    out = Image.alpha_composite(im, make_layer(im.size, text, layout, size_pct, opacity))
    buf = io.BytesIO()
    if fmt == "JPEG":
        out.convert("RGB").save(buf, "JPEG", quality=92)
    elif fmt == "PNG":
        out.save(buf, "PNG", optimize=True)
    else:
        out.save(buf, "WEBP", quality=92)
    return buf.getvalue(), IMAGE_FORMATS[fmt]


def stamp_pdf(data: bytes, text: str, layout: str, size_pct: int, opacity: int) -> bytes:
    """Stamp every page of a PDF; the original text stays selectable, the watermark is an image on top."""
    doc = fitz.open(stream=data, filetype="pdf")
    try:
        if doc.needs_pass:
            raise ValueError("PDF ini diberi password.")
        if doc.page_count > MAX_PDF_PAGES:
            raise ValueError(f"PDF terlalu panjang (maksimal {MAX_PDF_PAGES} halaman).")
        for page in doc:
            shown = page.rect  # the page as the viewer shows it (after /Rotate)
            layer = make_layer((round(shown.width * 2), round(shown.height * 2)), text, layout, size_pct, opacity)
            # PyMuPDF places images in unrotated page coordinates, so turn the layer back by the page rotation
            layer = layer.rotate(page.rotation, expand=True)
            png = io.BytesIO()
            layer.save(png, "PNG")
            page.insert_image(shown * page.derotation_matrix, stream=png.getvalue(), overlay=True)
        return doc.tobytes(deflate=True)
    finally:
        doc.close()


def stamp_file(data: bytes, text: str, layout: str, size_pct: int, opacity: int) -> tuple[bytes, str]:
    """Stamp an image or a PDF (told apart by content, not by file name); returns (bytes, extension)."""
    try:
        if data[:5] == b"%PDF-":
            return stamp_pdf(data, text, layout, size_pct, opacity), "pdf"
        return stamp_image(data, text, layout, size_pct, opacity)
    except (OSError, RuntimeError) as e:  # Pillow and PyMuPDF signal an unreadable file this way
        raise ValueError("File tidak bisa dibaca sebagai gambar atau PDF.") from e
