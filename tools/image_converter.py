from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageOps

FORMAT_MAP = {
    "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP",
    "tiff": "TIFF", "tif": "TIFF", "bmp": "BMP", "gif": "GIF",
}
QUALITY_FORMATS = {"JPEG", "WEBP"}
SIZE_LIMITABLE = {"JPEG", "WEBP", "PNG"}

def _flatten(img: Image.Image, fmt: str) -> Image.Image:
    """JPEG tidak punya alpha: tempel di atas putih (convert langsung membuat transparan jadi hitam)."""
    if fmt != "JPEG":
        return img
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, "white")
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return img.convert("RGB") if img.mode != "RGB" else img

def _encode(img: Image.Image, fmt: str, quality: int | None, max_bytes: int | None) -> bytes:
    def save(im: Image.Image, q: int | None) -> bytes:
        kwargs = {}
        if fmt in QUALITY_FORMATS and q:
            kwargs["quality"] = q
        if fmt == "PNG":
            kwargs["optimize"] = True
        buf = BytesIO()
        im.save(buf, format=fmt, **kwargs)
        return buf.getvalue()

    if not max_bytes or fmt not in SIZE_LIMITABLE:
        return save(img, quality)

    # shortcut: PNG lossless tidak punya kualitas, jadi hanya mengecil lewat resize; berhenti kalau sisi terpendek < 50px
    start = quality or 95
    steps = list(range(start, 15, -5)) or [start] if fmt in QUALITY_FORMATS else [None]
    while True:
        for q in steps:
            data = save(img, q)
            if len(data) <= max_bytes:
                return data
        if min(img.size) < 50:
            return data
        img = img.resize((max(1, int(img.width * 0.9)), max(1, int(img.height * 0.9))), Image.LANCZOS)

def convert_images(
    input_dir: Path,
    output_dir: Path,
    source_extensions: list[str],
    target_format: str | None,
    max_kb: int | None = None,
    quality: int | None = None,
    max_side: int | None = None,
) -> None:
    """target_format None/"keep" = pertahankan format tiap file (mode compress)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    keep = not target_format or target_format.lower() == "keep"
    target_ext = None if keep else target_format.lower().lstrip(".")

    source_exts = {f".{e.lower().lstrip('.')}" for e in source_extensions}
    files = [f for f in input_dir.iterdir() if f.suffix.lower() in source_exts]

    if not files:
        print(f"Tidak ada file dengan ekstensi {source_exts} yang ditemukan di: {input_dir}")
        return

    label = "format asli" if keep else f".{target_ext.upper()}"
    print(f"Ditemukan {len(files)} file untuk diproses -> {label}")
    print(f"Folder output: {output_dir}\n")

    success, failed = 0, 0
    for file in sorted(files):
        ext = file.suffix.lower().lstrip(".") if keep else target_ext
        fmt = FORMAT_MAP.get(ext, ext.upper())
        output_path = output_dir / f"{file.stem}.{ext}"
        try:
            with Image.open(file) as img:
                img = ImageOps.exif_transpose(img)  # foto HP: terapkan rotasi EXIF sebelum metadata dibuang
                if max_side:
                    img.thumbnail((max_side, max_side), Image.LANCZOS)
                output_path.write_bytes(_encode(_flatten(img, fmt), fmt, quality, max_kb * 1024 if max_kb else None))
            print(f"  [SUKSES] {file.name} -> {output_path.name}")
            success += 1
        except Exception as e:
            print(f"  [GAGAL]  {file.name}: {e}")
            failed += 1

    print(f"\nSelesai. {success} berhasil, {failed} gagal.")

def main() -> None:
    parser = argparse.ArgumentParser(description="Batch image converter & compressor")
    parser.add_argument("--input", type=Path, default=Path("import/image_converter"), help="Folder sumber gambar")
    parser.add_argument("--output", type=Path, default=Path("export/image_converter"), help="Folder output")
    parser.add_argument("--from", dest="source_formats", nargs="+", default=["bmp"], metavar="EXT", help="Ekstensi sumber")
    parser.add_argument("--to", dest="target_format", default="jpg", metavar="EXT", help='Format target, atau "keep" untuk format asli')
    parser.add_argument("--max-kb", type=int, default=None, help="Batas ukuran (KB) untuk JPEG/WEBP/PNG")
    parser.add_argument("--quality", type=int, default=None, help="Kualitas JPEG/WEBP (1-100)")
    parser.add_argument("--max-side", type=int, default=None, help="Sisi terpanjang maksimum (px)")
    args = parser.parse_args()

    convert_images(args.input, args.output, args.source_formats, args.target_format, args.max_kb, args.quality, args.max_side)

if __name__ == "__main__":
    main()
