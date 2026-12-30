from __future__ import annotations

import fitz
import qrcode
from PIL import Image, ImageOps
import io
import os
from datetime import datetime
import subprocess

def create_export_folder():
    if not os.path.exists("export"):
        os.makedirs("export")
        print("✓ Folder 'export' dibuat")

def get_user_input():
    print("\n" + "="*50)
    print("📱 QR CODE GENERATOR")
    print("="*50)
    text = input("\nMasukkan teks/URL yang ingin di-encode: ").strip()
    
    if not text:
        print("❌ Teks tidak boleh kosong!")
        return get_user_input()
    
    return text

def ask_for_logo():
    while True:
        choice = input("\nTambahkan gambar/logo di tengah QR code? (y/n): ").strip().lower()
        if choice in ['y', 'n']:
            return choice == 'y'
        print("❌ Input tidak valid. Gunakan 'y' atau 'n'")

def get_logo_path():
    try:
        script = '''
        tell application "System Events"
            activate
            set selectedFiles to choose file with prompt "Pilih gambar/logo (PNG, JPG, SVG, dll):" of type {"public.image", "public.svg-image"}
            return POSIX path of selectedFiles
        end tell
        '''
        
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode == 0 and result.stdout.strip():
            file_path = result.stdout.strip()
            return file_path
        else:
            print("❌ Tidak ada file yang dipilih. Membatalkan...")
            return None
            
    except Exception as e:
        print(f"❌ Error membuka file picker: {e}")
        print("Silakan masukkan path secara manual:")
        return input("Path ke gambar: ").strip() or None

def ask_logo_color():
    while True:
        choice = input("Tampilkan logo dalam warna? (y/n): ").strip().lower()
        if choice in ['y', 'n']:
            return choice == 'y'
        print("❌ Input tidak valid. Gunakan 'y' atau 'n'")

def load_logo(path: str, color_mode: bool = True) -> Image.Image:
    """The logo as RGBA. Raises ValueError when it cannot be read: a QR without the asked-for logo is not a result."""
    try:
        if path.lower().endswith('.svg'):
            with fitz.open(path) as svg:
                zoom = 1000 / max(svg[0].rect.width, svg[0].rect.height)
                path = io.BytesIO(svg[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=True).tobytes("png"))
        with Image.open(path) as opened:
            logo = opened.convert('RGBA')
    except (OSError, RuntimeError, ValueError, ZeroDivisionError, IndexError, Image.DecompressionBombError) as e:
        raise ValueError("Logo tidak bisa dibaca sebagai gambar.") from e
    if not color_mode:
        gray = logo.convert('L')
        logo = Image.merge('RGBA', (gray, gray, gray, logo.getchannel('A')))
    return logo


def add_logo_to_qr(qr_img: Image.Image, logo: Image.Image) -> Image.Image:
    side = min(qr_img.size) // 3  # the QR has the highest error correction, so it still scans with this much covered
    logo = ImageOps.contain(logo, (side, side), Image.Resampling.LANCZOS)
    out = qr_img.convert('RGB')
    out.paste(logo, ((out.width - logo.width) // 2, (out.height - logo.height) // 2), logo)
    return out


def build_qr(text: str, logo: Image.Image | None = None) -> Image.Image:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(text)
    try:
        qr.make(fit=True)
    except (ValueError, qrcode.exceptions.DataOverflowError) as e:
        raise ValueError("Teks terlalu panjang untuk satu QR.") from e

    img = qr.make_image(fill_color="black", back_color="white").convert('RGB')
    return add_logo_to_qr(img, logo) if logo else img


def get_output_filename():
    custom_name = input("\nNama file khusus? (kosongkan untuk hanya timestamp): ").strip()
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if custom_name:
        if custom_name.lower().endswith('.png'):
            custom_name = custom_name[:-4]
        filename = f"{timestamp}_{custom_name}.png"
    else:
        filename = f"{timestamp}.png"
    
    return filename

def main():
    create_export_folder()
    
    text = get_user_input()

    logo_path = None
    color_option = True
    if ask_for_logo():
        logo_path = get_logo_path()
        if logo_path:
            color_option = ask_logo_color()
        else:
            print("⚠️ Logo diabaikan, melanjutkan tanpa logo...")

    img = build_qr(text, load_logo(logo_path, color_option) if logo_path else None)
    
    filename = get_output_filename()
    output_path = os.path.join("export", filename)
    
    img.save(output_path)
    
    print(f"\n✓ QR code berhasil dibuat!")
    print(f"📁 Disimpan di: {output_path}")
    print(f"📝 Teks yang di-encode: {text}")
    print("="*50 + "\n")

if __name__ == "__main__":
    main()
