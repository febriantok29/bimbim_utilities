#!/usr/bin/env python3
"""
PDF Utilities - Core library and CLI for basic PDF operations.
Uses pypdf (pypdf>=3.0.0). No external system dependencies.
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from pypdf import PdfReader, PdfWriter, PageObject, Transformation
from pypdf.errors import PdfReadError


def merge_pdfs(input_paths: List[Path], output_path: Path) -> int:
    """Merge multiple PDFs into one. Returns page count."""
    writer = PdfWriter()
    total_pages = 0
    for path in input_paths:
        try:
            reader = PdfReader(path)
            for page in reader.pages:
                writer.add_page(page)
                total_pages += 1
        except PdfReadError as e:
            raise ValueError(f"Failed to read {path}: {e}") from e
    writer.write(output_path)
    return total_pages


def split_pdf(input_path: Path, output_dir: Path, pages_per_file: int = 1) -> List[Path]:
    """Split PDF into multiple files, N pages each. Returns list of output paths."""
    reader = PdfReader(input_path)
    total = len(reader.pages)
    outputs = []

    for i in range(0, total, pages_per_file):
        writer = PdfWriter()
        end = min(i + pages_per_file, total)
        for page_num in range(i, end):
            writer.add_page(reader.pages[page_num])

        out_path = output_dir / f"{input_path.stem}_part{i // pages_per_file + 1:03d}.pdf"
        writer.write(out_path)
        outputs.append(out_path)

    return outputs


def extract_pages(input_path: Path, output_path: Path, page_numbers: List[int]) -> int:
    """Extract specific pages (1-indexed) to new PDF. Returns page count."""
    reader = PdfReader(input_path)
    total = len(reader.pages)
    writer = PdfWriter()
    count = 0

    for n in page_numbers:
        if 1 <= n <= total:
            writer.add_page(reader.pages[n - 1])
            count += 1
        else:
            raise ValueError(f"Page {n} out of range (1-{total})")

    writer.write(output_path)
    return count


def parse_page_sections(text: str) -> List[Tuple[str, List[int]]]:
    """Parse lines like 'Label: start-end' (or 'Label: N', or a bare range/number
    with no label) into a list of (label, page_numbers). Raises ValueError on a
    malformed line, naming the offending line number."""
    sections: List[Tuple[str, List[int]]] = []
    for i, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        if ":" in line:
            label, _, range_part = line.partition(":")
            label = label.strip()
        else:
            label, range_part = "", line
        range_part = range_part.strip()
        if not label:
            label = f"Bagian {len(sections) + 1}"

        if "-" in range_part:
            start_str, _, end_str = range_part.partition("-")
            try:
                start, end = int(start_str.strip()), int(end_str.strip())
            except ValueError:
                raise ValueError(f"Baris {i} tidak valid: '{line}'")
            if start > end:
                raise ValueError(f"Baris {i}: halaman awal ({start}) lebih besar dari akhir ({end})")
            pages = list(range(start, end + 1))
        else:
            try:
                pages = [int(range_part)]
            except ValueError:
                raise ValueError(f"Baris {i} tidak valid: '{line}'")

        sections.append((label, pages))

    if not sections:
        raise ValueError("Isi minimal 1 baris rentang halaman.")
    return sections


def split_to_single_pages(input_path: Path, output_dir: Path) -> List[Path]:
    """Split PDF into single-page PDFs. Returns list of output paths."""
    return split_pdf(input_path, output_dir, pages_per_file=1)


def rotate_pages(input_path: Path, output_path: Path, page_angles: List[Tuple[int, int]]) -> int:
    """Rotate specific pages. page_angles: list of (page_num_1_indexed, angle_degrees).
    Angle must be multiple of 90. Returns pages modified."""
    reader = PdfReader(input_path)
    writer = PdfWriter()
    modified = 0
    angles = dict(page_angles)

    for i, page in enumerate(reader.pages):
        page_num = i + 1
        if page_num in angles:
            angle = angles[page_num] % 360
            if angle % 90 != 0:
                raise ValueError(f"Angle must be multiple of 90, got {angle}")
            page.rotate(angle)
            modified += 1
        writer.add_page(page)

    writer.write(output_path)
    return modified


def delete_pages(input_path: Path, output_path: Path, page_numbers: List[int]) -> int:
    """Delete specific pages (1-indexed). Returns pages removed."""
    reader = PdfReader(input_path)
    total = len(reader.pages)
    writer = PdfWriter()
    removed = 0
    delete_set = set(page_numbers)

    for i, page in enumerate(reader.pages):
        page_num = i + 1
        if page_num not in delete_set:
            writer.add_page(page)
        else:
            removed += 1

    writer.write(output_path)
    return removed


def extract_text(input_path: Path, output_path: Optional[Path] = None) -> str:
    """Extract text from all pages. Returns text; writes to file if output_path given."""
    reader = PdfReader(input_path)
    texts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            texts.append(text)

    full_text = "\n\n".join(texts)
    if output_path:
        output_path.write_text(full_text, encoding="utf-8")
    return full_text


def pdf_info(input_path: Path) -> dict:
    """Return PDF metadata and page info."""
    reader = PdfReader(input_path)
    meta = reader.metadata or {}
    return {
        "pages": len(reader.pages),
        "title": meta.get("/Title", ""),
        "author": meta.get("/Author", ""),
        "subject": meta.get("/Subject", ""),
        "creator": meta.get("/Creator", ""),
        "producer": meta.get("/Producer", ""),
        "creation_date": meta.get("/CreationDate", ""),
        "modification_date": meta.get("/ModDate", ""),
        "page_sizes": [
            (float(page.mediabox.width), float(page.mediabox.height))
            for page in reader.pages
        ],
    }


def images_to_pdf(image_paths: List[Path], output_path: Path, max_kb: Optional[int] = None) -> int:
    """Convert images to PDF (one per page). Returns page count.

    max_kb: batas ukuran total PDF; kualitas JPEG diturunkan, lalu dimensi gambar diperkecil.
    """
    from io import BytesIO

    from pypdf import PdfWriter
    from PIL import Image

    imgs = []
    for img_path in image_paths:
        with Image.open(img_path) as img:
            imgs.append(img.convert("RGB"))

    def build(images, quality=None) -> bytes:
        writer = PdfWriter()
        for img in images:
            writer.add_page(PdfReader(BytesIO(img_to_pdf_bytes(img, quality))).pages[0])
        buf = BytesIO()
        writer.write(buf)
        return buf.getvalue()

    if not max_kb:
        output_path.write_bytes(build(imgs))
        return len(imgs)

    while True:
        for quality in range(95, 15, -5):
            data = build(imgs, quality)
            # shortcut: stop when the shortest side < 50px, so it cannot loop forever
            if len(data) <= max_kb * 1024 or (quality == 20 and min(min(i.size) for i in imgs) < 50):
                output_path.write_bytes(data)
                return len(imgs)
        imgs = [i.resize((int(i.width * 0.9), int(i.height * 0.9)), Image.LANCZOS) for i in imgs]


def img_to_pdf_bytes(img, quality=None) -> bytes:
    """Convert PIL Image to PDF bytes."""
    from io import BytesIO

    buf = BytesIO()
    img.save(buf, format="PDF", **({"quality": quality} if quality else {}))
    return buf.getvalue()


def pdf_to_images(input_path: Path, output_dir: Path, fmt: str = "PNG", dpi: int = 150) -> List[Path]:
    """Convert PDF pages to images. Requires pdf2image + poppler. Returns list of output paths."""
    try:
        from pdf2image import convert_from_path
    except ImportError:
        raise RuntimeError("pdf2image not installed. Install with: pip install pdf2image")

    # Map format to file extension
    ext_map = {"PNG": "png", "JPEG": "jpg", "TIFF": "tiff"}
    ext = ext_map.get(fmt.upper(), fmt.lower())

    images = convert_from_path(input_path, dpi=dpi)
    outputs = []
    for i, img in enumerate(images):
        # JPEG does not support alpha channel; convert RGBA/LA/PA to RGB
        if fmt.upper() == "JPEG" and img.mode in ("RGBA", "LA", "PA", "P"):
            img = img.convert("RGB")
        out_path = output_dir / f"{input_path.stem}_page{i + 1:03d}.{ext}"
        img.save(out_path, fmt)
        outputs.append(out_path)
    return outputs


def pdf_to_docx(input_path: Path, output_path: Path) -> None:
    """Convert a PDF to an editable Word (.docx) document. Requires pdf2docx."""
    try:
        from pdf2docx import Converter
    except ImportError:
        raise RuntimeError("pdf2docx not installed. Install with: pip install pdf2docx")

    cv = Converter(str(input_path))
    try:
        cv.convert(str(output_path))
    finally:
        cv.close()


MARKDOWN_PDF_CSS = """
body { font-family: sans-serif; font-size: 11pt; }
h1 { font-size: 22pt; } h2 { font-size: 17pt; } h3 { font-size: 14pt; }
pre { background-color: #f3f3f3; padding: 6px; font-family: monospace; font-size: 9pt; }
code { font-family: monospace; background-color: #f3f3f3; }
table { border-collapse: collapse; }
th, td { border: 1px solid #888; padding: 4px; }
blockquote { margin-left: 12px; padding-left: 8px; border-left: 3px solid #aaa; color: #555; }
"""


def markdown_to_pdf(md_text: str, output_path: Path) -> None:
    """Render Markdown to an A4 PDF. Requires markdown-it-py (PyMuPDF Story does the layout)."""
    try:
        from markdown_it import MarkdownIt
    except ImportError:
        raise RuntimeError("markdown-it-py not installed. Install with: pip install markdown-it-py")
    import fitz

    # commonmark keeps raw HTML escaped, so input can't inject markup
    html = MarkdownIt("commonmark").enable("table").render(md_text)
    # shortcut: no remote images and no emoji glyphs (Story's default fonts), upgrade to WeasyPrint if needed
    story = fitz.Story(html=html, user_css=MARKDOWN_PDF_CSS)
    writer = fitz.DocumentWriter(str(output_path))
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (50, 50, -50, -50)
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()


A4_PORTRAIT = (595, 842)
IMAGE_PAGE_MARGIN = 24
MAX_STACKED_HEIGHT = 30000


def merge_documents(paths: List[Path], output_path: Path) -> int:
    """Merge PDFs and images (in the given order) into one PDF. Returns page count.

    PDF pages are copied as-is. Each image becomes an A4 page (orientation follows the image),
    scaled to fit inside a margin, with EXIF rotation applied.
    """
    import fitz
    from io import BytesIO
    from PIL import Image, ImageOps, UnidentifiedImageError

    out = fitz.open()
    for path in paths:
        if path.suffix.lower() == ".pdf":
            try:
                with fitz.open(path) as src:
                    out.insert_pdf(src)
            except Exception as e:
                raise ValueError(f"Gagal membaca {path.name}: {e}") from e
            continue
        try:
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img)
                has_alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
                buf = BytesIO()
                # shortcut: images are re-encoded (JPEG q90, PNG when there is alpha); keep the original if the size must be identical
                if has_alpha:
                    img.convert("RGBA").save(buf, format="PNG")
                else:
                    img.convert("RGB").save(buf, format="JPEG", quality=90)
                width, height = img.size
        except (UnidentifiedImageError, OSError) as e:
            raise ValueError(f"{path.name} bukan PDF atau gambar yang dikenal.") from e
        page_w, page_h = A4_PORTRAIT if height >= width else A4_PORTRAIT[::-1]
        page = out.new_page(width=page_w, height=page_h)
        page.insert_image(fitz.Rect(0, 0, page_w, page_h) + (IMAGE_PAGE_MARGIN, IMAGE_PAGE_MARGIN, -IMAGE_PAGE_MARGIN, -IMAGE_PAGE_MARGIN),
                          stream=buf.getvalue(), keep_proportion=True)
    count = out.page_count
    out.save(output_path, garbage=3, deflate=True)
    out.close()
    return count


# (scale, JPEG quality) tried in order until the PDF fits; each step starts again from the original bytes.
SHRINK_STEPS = [(1.0, 80), (1.0, 65), (0.8, 55), (0.65, 45), (0.5, 40), (0.4, 30)]


def _recompress_images(doc, scale: float, quality: float) -> None:
    """Re-encode the images of an open PDF as JPEG (and scale them down); an image is replaced only if it gets smaller."""
    import fitz
    from io import BytesIO
    from PIL import Image

    done = set()
    for page in doc:
        for img in page.get_images(full=True):
            xref, smask = img[0], img[1]
            if xref in done:
                continue
            done.add(xref)
            try:
                if smask:
                    # shortcut: a really transparent image is left alone; one whose mask is fully opaque (common for RGBA PNGs) can lose it
                    mask = fitz.Pixmap(doc, smask).samples
                    if mask.count(255) != len(mask):
                        continue
                pix = fitz.Pixmap(doc, xref)
                if pix.alpha or pix.colorspace is None:
                    continue
                if pix.colorspace.n not in (1, 3):
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                image = Image.frombytes("L" if pix.n == 1 else "RGB", (pix.width, pix.height), pix.samples)
                if scale < 1:
                    image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))), Image.LANCZOS)
                buf = BytesIO()
                image.save(buf, "JPEG", quality=quality)
                if buf.tell() < len(doc.xref_stream_raw(xref)):
                    page.replace_image(xref, stream=buf.getvalue())
                    if smask:
                        doc.xref_set_key(xref, "SMask", "null")
            except Exception:
                continue  # an image MuPDF or Pillow cannot decode stays as it is


def shrink_pdf(data: bytes, max_bytes: int) -> Tuple[bytes, bool]:
    """Make a PDF at most max_bytes by recompressing its images, as little as needed. Returns (bytes, reached)."""
    import fitz

    best = data
    for scale, quality in [(None, 0)] + SHRINK_STEPS:
        with fitz.open(stream=data, filetype="pdf") as doc:
            if scale is not None:
                _recompress_images(doc, scale, quality)
            candidate = doc.tobytes(garbage=4, deflate=True, deflate_images=True, deflate_fonts=True)
        if len(candidate) < len(best):
            best = candidate
        if len(best) <= max_bytes:
            return best, True
    return best, False


# One fixed (scale, JPEG quality) step per preset, used when no target size is given.
COMPRESS_LEVELS = {"ringan": (1.0, 80), "sedang": (0.8, 55), "kuat": (0.5, 40)}


def compress_pdf(data: bytes, level: Optional[str] = None, max_bytes: Optional[int] = None) -> Tuple[bytes, bool]:
    """Compress a PDF by recompressing its images. With max_bytes the smallest sufficient step is used,
    otherwise the preset `level`. Never returns more bytes than it was given. Returns (bytes, reached);
    reached is False only when max_bytes could not be met."""
    import fitz

    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise ValueError("PDF ini dikunci dengan password.")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("File ini bukan PDF yang bisa dibaca.") from e

    if max_bytes:
        return shrink_pdf(data, max_bytes)
    if level not in COMPRESS_LEVELS:
        raise ValueError("Tingkat kompresi tidak dikenal.")
    scale, quality = COMPRESS_LEVELS[level]
    with fitz.open(stream=data, filetype="pdf") as doc:
        _recompress_images(doc, scale, quality)
        out = doc.tobytes(garbage=4, deflate=True, deflate_images=True, deflate_fonts=True)
    return (out if len(out) < len(data) else data), True


def arrange_pages(sources: List[bytes], layout: List[dict], cuts: List[int], output_dir: Path, base: str,
                  max_bytes: Optional[int] = None, too_big: Optional[list] = None) -> List[Path]:
    """Build PDFs from page tiles. layout items: {"src": i, "page": 1-based, "rot": 0|90|180|270} or {"blank": True}.

    cuts are positions k (1..len(layout)-1) where a new file starts before tile k. Returns the written paths
    (base.pdf when there are no cuts, else base_1.pdf, base_2.pdf, ...).
    max_bytes: every file is shrunk to this size when possible; files that stay larger are appended to too_big as (name, size).
    """
    import fitz

    if not layout:
        raise ValueError("Tidak ada halaman untuk disimpan.")
    docs = []
    try:
        for index, data in enumerate(sources):
            try:
                doc = fitz.open(stream=data, filetype="pdf")
            except Exception as e:
                raise ValueError(f"File ke-{index + 1} bukan PDF yang bisa dibaca.") from e
            docs.append(doc)
            if doc.needs_pass:
                raise ValueError(f"File ke-{index + 1} dikunci dengan password.")

        for tile in layout:
            if tile.get("blank"):
                continue
            src, page = tile.get("src"), tile.get("page")
            if not isinstance(src, int) or not 0 <= src < len(docs):
                raise ValueError("Sumber halaman tidak dikenal.")
            if not isinstance(page, int) or not 1 <= page <= docs[src].page_count:
                raise ValueError(f"Halaman {page} tidak ada di file ke-{src + 1}.")
            if tile.get("rot", 0) not in (0, 90, 180, 270):
                raise ValueError("Sudut putar harus kelipatan 90.")
        if any(not isinstance(c, int) or not 1 <= c < len(layout) for c in cuts):
            raise ValueError("Titik pecah harus berada di antara dua halaman.")

        bounds = [0] + sorted(set(cuts)) + [len(layout)]
        outputs = []
        for part, (start, end) in enumerate(zip(bounds, bounds[1:]), start=1):
            out = fitz.open()
            for tile in layout[start:end]:
                if tile.get("blank"):
                    out.new_page(width=A4_PORTRAIT[0], height=A4_PORTRAIT[1])
                    continue
                out.insert_pdf(docs[tile["src"]], from_page=tile["page"] - 1, to_page=tile["page"] - 1)
                added = out[-1]
                added.set_rotation((added.rotation + tile.get("rot", 0)) % 360)
            path = output_dir / (f"{base}.pdf" if len(bounds) == 2 else f"{base}_{part}.pdf")
            data = out.tobytes(garbage=4, deflate=True)
            out.close()
            if max_bytes:
                data, reached = shrink_pdf(data, max_bytes)
                if not reached and too_big is not None:
                    too_big.append((path.name, len(data)))
            path.write_bytes(data)
            outputs.append(path)
        return outputs
    finally:
        for doc in docs:
            doc.close()


def render_pages(pdf_path: Path, dpi: int = 150):
    """Render every page of a PDF to a PIL image with PyMuPDF (no poppler needed)."""
    import fitz
    from PIL import Image

    images = []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            images.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    return images


def stack_vertical(images):
    """Stack images top to bottom on white; narrower ones are scaled up to the widest."""
    from PIL import Image

    width = max(i.width for i in images)
    scaled = [i if i.width == width else i.resize((width, round(i.height * width / i.width)), Image.LANCZOS) for i in images]
    total = sum(i.height for i in scaled)
    # shortcut: limit of 30000 px so it fits in JPEG (65500 px) and memory; beyond that use a smaller DPI / per page
    if total > MAX_STACKED_HEIGHT:
        raise ValueError(f"Gambar panjang akan setinggi {total} px (maks {MAX_STACKED_HEIGHT}). Kecilkan DPI atau pilih \"per halaman\".")
    canvas = Image.new("RGB", (width, total), "white")
    y = 0
    for img in scaled:
        canvas.paste(img, (0, y))
        y += img.height
    return canvas


def main():
    parser = argparse.ArgumentParser(
        description="PDF Utilities - merge, split, extract, rotate, convert",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  pdf_utils.py merge file1.pdf file2.pdf -o merged.pdf
  pdf_utils.py split large.pdf -o output_dir -p 2
  pdf_utils.py extract input.pdf -p 1 3 5 -o pages.pdf
  pdf_utils.py rotate input.pdf -o rotated.pdf --rotate 1:90 3:180
  pdf_utils.py delete input.pdf -p 1 2 -o no_first_two.pdf
  pdf_utils.py text input.pdf -o text.txt
  pdf_utils.py info input.pdf
  pdf_utils.py images-to-pdf img1.jpg img2.png -o output.pdf
  pdf_utils.py pdf-to-images input.pdf -o img_dir --dpi 200
        """,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # merge
    p = sub.add_parser("merge", help="Merge multiple PDFs")
    p.add_argument("inputs", nargs="+", type=Path, help="Input PDF files")
    p.add_argument("-o", "--output", type=Path, required=True, help="Output PDF")

    # split
    p = sub.add_parser("split", help="Split PDF into chunks of N pages")
    p.add_argument("input", type=Path, help="Input PDF")
    p.add_argument("-o", "--output-dir", type=Path, required=True, help="Output directory")
    p.add_argument("-p", "--pages", type=int, default=1, help="Pages per output file (default: 1)")

    # split-single (alias for split -p 1)
    p = sub.add_parser("split-single", help="Split PDF into single-page PDFs")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output-dir", type=Path, required=True)

    # extract
    p = sub.add_parser("extract", help="Extract specific pages to new PDF")
    p.add_argument("input", type=Path)
    p.add_argument("-p", "--pages", nargs="+", type=int, required=True, help="Page numbers (1-indexed)")
    p.add_argument("-o", "--output", type=Path, required=True)

    # rotate
    p = sub.add_parser("rotate", help="Rotate specific pages")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--rotate", nargs="+", required=True,
                   help="Page:angle pairs (e.g., 1:90 3:180). Angle multiple of 90.")

    # delete
    p = sub.add_parser("delete", help="Delete specific pages")
    p.add_argument("input", type=Path)
    p.add_argument("-p", "--pages", nargs="+", type=int, required=True, help="Page numbers to delete")
    p.add_argument("-o", "--output", type=Path, required=True)

    # text
    p = sub.add_parser("text", help="Extract text from PDF")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path, help="Output text file (default: stdout)")

    # info
    p = sub.add_parser("info", help="Show PDF metadata and page info")
    p.add_argument("input", type=Path)

    # images-to-pdf
    p = sub.add_parser("images-to-pdf", help="Convert images to PDF")
    p.add_argument("inputs", nargs="+", type=Path, help="Image files")
    p.add_argument("-o", "--output", type=Path, required=True)

    # pdf-to-images
    p = sub.add_parser("pdf-to-images", help="Convert PDF pages to images (requires pdf2image + poppler)")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output-dir", type=Path, required=True)
    p.add_argument("--fmt", default="PNG", choices=["PNG", "JPEG", "TIFF"], help="Output format")
    p.add_argument("--dpi", type=int, default=150, help="DPI for rendering")

    args = parser.parse_args()

    try:
        if args.cmd == "merge":
            count = merge_pdfs(args.inputs, args.output)
            print(f"Merged {len(args.inputs)} PDFs ({count} pages) -> {args.output}")

        elif args.cmd == "split":
            args.output_dir.mkdir(parents=True, exist_ok=True)
            outputs = split_pdf(args.input, args.output_dir, args.pages)
            print(f"Split into {len(outputs)} files in {args.output_dir}")

        elif args.cmd == "split-single":
            args.output_dir.mkdir(parents=True, exist_ok=True)
            outputs = split_to_single_pages(args.input, args.output_dir)
            print(f"Split into {len(outputs)} single-page PDFs in {args.output_dir}")

        elif args.cmd == "extract":
            count = extract_pages(args.input, args.output, args.pages)
            print(f"Extracted {count} pages -> {args.output}")

        elif args.cmd == "rotate":
            pairs = []
            for pair in args.rotate:
                page_str, angle_str = pair.split(":")
                pairs.append((int(page_str), int(angle_str)))
            count = rotate_pages(args.input, args.output, pairs)
            print(f"Rotated {count} pages -> {args.output}")

        elif args.cmd == "delete":
            count = delete_pages(args.input, args.output, args.pages)
            print(f"Deleted {count} pages -> {args.output}")

        elif args.cmd == "text":
            text = extract_text(args.input, args.output)
            if not args.output:
                print(text)
            else:
                print(f"Extracted text -> {args.output}")

        elif args.cmd == "info":
            info = pdf_info(args.input)
            print(f"Pages: {info['pages']}")
            print(f"Title: {info['title'] or '(none)'}")
            print(f"Author: {info['author'] or '(none)'}")
            print(f"Subject: {info['subject'] or '(none)'}")
            print(f"Creator: {info['creator'] or '(none)'}")
            print(f"Producer: {info['producer'] or '(none)'}")
            print(f"Created: {info['creation_date'] or '(none)'}")
            print(f"Modified: {info['modification_date'] or '(none)'}")
            for i, (w, h) in enumerate(info['page_sizes'], 1):
                print(f"  Page {i}: {w:.0f} x {h:.0f} pts")

        elif args.cmd == "images-to-pdf":
            count = images_to_pdf(args.inputs, args.output)
            print(f"Converted {count} images -> {args.output}")

        elif args.cmd == "pdf-to-images":
            args.output_dir.mkdir(parents=True, exist_ok=True)
            outputs = pdf_to_images(args.input, args.output_dir, args.fmt, args.dpi)
            print(f"Converted {len(outputs)} pages to {args.output_dir}")

    except (ValueError, PdfReadError, RuntimeError, FileNotFoundError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()