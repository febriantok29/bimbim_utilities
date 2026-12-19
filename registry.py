"""The single list of tools. The sidebar, home page, PDF hub and search all read from here."""
from __future__ import annotations


def _tool(key, endpoint, tag, title, desc, icon, keywords="", *, group=None, params=None,
          endpoints=None, also_in=(), tabs=None):
    return {
        "key": key,
        "endpoint": endpoint,
        "endpoints": endpoints or [endpoint],
        "params": params or {},
        "tag": tag,
        "title": title,
        "desc": desc,
        "icon": icon,
        "keywords": keywords,
        "group": group,
        "also_in": list(also_in),
        "tabs": tabs,
    }


CATEGORIES = [
    {
        "key": "gambar",
        "title": "Gambar & Video",
        "tools": [
            _tool("image-convert", "image_converter_page", ".IMG", "Image Converter",
                  "Ubah format gambar (JPG, JPEG, PNG, WEBP, …), bisa banyak sekaligus.", "image",
                  "convert ubah format jpg jpeg png webp bmp tiff gif gambar foto"),
            _tool("image-compress", "image_converter_page", ".KB", "Compress Image",
                  "Kecilkan ukuran gambar sampai batas KB tertentu.", "compress",
                  "compress kompres kecilkan perkecil ukuran kb resize foto gambar upload", params={"mode": "compress"}),
            _tool("remove-bg", "remove_bg_page", ".BG", "Remove Background",
                  "Ganti warna background gambar.", "layers", "hapus latar background transparan",
                  endpoints=["remove_bg_page", "remove_bg_process"]),
            _tool("watermark", "watermark_page", ".WM", "Watermark",
                  "Tulis teks (mis. untuk siapa dan kapan) di atas foto KTP, dokumen, atau PDF supaya tidak disalahgunakan.", "stamp",
                  "watermark tanda air cap teks ktp kk dokumen foto pdf privasi lindungi", also_in=["pdf"]),
            _tool("video-convert", "video_converter_page", ".VID", "Video Converter",
                  "Convert video antar format (MP4/MOV/MKV/WEBM/AVI/FLV/WMV), bisa banyak sekaligus.", "film",
                  "video ubah format mp4 mov mkv webm avi flv wmv ffmpeg webm-ke-mp4"),
        ],
    },
    {
        "key": "pdf",
        "title": "PDF & Dokumen",
        "endpoint": "pdf_utils_page",
        "tools": [
            _tool("pdf-merge", "pdf_merge", "merge", "Gabung PDF & Gambar", "Gabung PDF dan gambar dalam satu urutan, hasilnya PDF atau gambar.", "merge",
                  "merge gabung satukan pdf gambar foto jpg png image jadi", group="Struktur", also_in=["gambar"]),
            _tool("pdf-split", "pdf_split", "split", "Pecah PDF", "Pecah 1 PDF jadi beberapa file per N halaman.", "split",
                  "split pecah bagi pdf", group="Struktur"),
            _tool("pdf-arrange", "pdf_arrange", "arrange", "Atur Halaman PDF",
                  "Urutkan, hapus, putar, gandakan, tambah halaman, dan pecah PDF dalam satu layar.", "split",
                  "atur urut susun ulang geser reorder rearrange arrange pecah hapus tambah halaman slide kosong pdf",
                  endpoints=["pdf_arrange", "pdf_arrange_load", "pdf_arrange_build"], group="Struktur"),
            _tool("pdf-extract", "pdf_extract", "extract", "Ambil Halaman", "Ambil halaman tertentu jadi PDF baru.", "extract",
                  "extract ambil halaman pdf", group="Struktur"),
            _tool("pdf-sections", "pdf_extract_sections", "sections", "Pisah per Bagian", "Pisah PDF menurut bagian/bab.", "split",
                  "bab bagian section pisah pdf", group="Struktur"),
            _tool("pdf-rotate", "pdf_rotate", "rotate", "Putar Halaman", "Putar orientasi halaman tertentu.", "rotate",
                  "rotate putar orientasi pdf", group="Struktur"),
            _tool("pdf-delete", "pdf_delete", "delete", "Hapus Halaman", "Buang halaman tertentu dari PDF.", "trash",
                  "delete hapus buang halaman pdf", group="Struktur"),
            _tool("pdf-compress", "pdf_compress", "kb", "Kompres PDF", "Kecilkan ukuran PDF sampai batas KB/MB tertentu, atau pilih tingkat ringan sampai kuat.", "compress",
                  "kompres compress kecilkan perkecil ukuran kb mb pdf email upload", group="Konversi"),
            _tool("images-to-pdf", "pdf_images_to_pdf", "img→pdf", "Gambar ke PDF", "Gabung beberapa gambar jadi satu PDF, bisa dibatasi ukuran.", "images-to-pdf",
                  "gambar foto jpg png bmp jadi pdf kompres kb", group="Konversi", also_in=["gambar"]),
            _tool("markdown-to-pdf", "pdf_markdown_to_pdf", "md→pdf", "Markdown ke PDF", "Ubah teks Markdown atau file .md jadi PDF.", "pdf",
                  "markdown md teks jadi pdf", group="Konversi"),
            _tool("pdf-to-images", "pdf_to_images", "pdf→img", "PDF ke Gambar", "Render tiap halaman PDF jadi file gambar.", "pdf-to-images",
                  "pdf jadi gambar png jpg render halaman", group="Konversi", also_in=["gambar"]),
            _tool("pdf-to-word", "pdf_to_word", "pdf→doc", "PDF ke Word", "Ubah PDF jadi dokumen Word (.docx).", "text",
                  "pdf jadi word docx dokumen", group="Konversi"),
            _tool("pdf-to-pdfa", "pdf_to_pdfa", "pdf/a", "PDF ke PDF/A", "Ubah PDF jadi format arsip PDF/A.", "text",
                  "pdfa arsip pdf/a", group="Konversi"),
            _tool("pdf-text", "pdf_extract_text", "text", "Ambil Teks", "Ambil semua teks dalam PDF jadi file .txt.", "text",
                  "text teks ekstrak pdf txt", group="Info & Teks"),
            _tool("pdf-info", "pdf_info", "info", "Info PDF", "Lihat metadata & ukuran tiap halaman.", "info",
                  "info metadata ukuran halaman pdf", group="Info & Teks"),
            _tool("ocr", "ocr_page", ".OCR", "OCR ke PDF Searchable", "Scan/foto dokumen jadi PDF yang teksnya bisa di-search & di-copy.", "text",
                  "ocr scan foto dokumen searchable teks", group="Lainnya"),
            _tool("label", "envelope_label_page", ".LBL", "Label Amplop", "Cetak label amplop, pilih ukuran atau custom.", "label",
                  "label amplop cetak surat", group="Lainnya"),
        ],
    },
    {
        "key": "data",
        "title": "Data & Keuangan",
        "tools": [
            _tool("csv-merge", "csv_merger_page", ".CSV", "CSV Merger", "Gabung & rapikan mutasi CSV jadi 1 file.", "csv",
                  "csv gabung mutasi rekening bank"),
            _tool("text-to-sheet", "text_to_spreadsheet_page", ".XLS", "Text ke Spreadsheet", "Parse teks transaksi jadi CSV/XLSX.", "sheet",
                  "teks transaksi spreadsheet excel xlsx csv"),
        ],
    },
    {
        "key": "dev",
        "title": "Developer",
        "tools": [
            _tool("flutter", "flutter_cleanup_page", ".CLN", "Flutter Cleanup", "Bersihkan build/.dart_tool/Pods proyek Flutter dan cache paket ~/.pub-cache.", "trash",
                  "flutter dart pub cache build bersih hapus pods",
                  endpoints=["flutter_cleanup_page", "flutter_cleanup_browse", "flutter_cache_cleanup_page",
                             "flutter_cache_cleanup_register", "flutter_cache_cleanup_register_status",
                             "flutter_cache_cleanup_summary"],
                  tabs=[("Build", "flutter_cleanup_page"), ("Package Cache", "flutter_cache_cleanup_page")]),
            _tool("brew", "brew_page", ".BRW", "Homebrew Update",
                  "Jalankan brew update, upgrade, autoremove, dan cleanup sekaligus (hanya di komputer ini).", "refresh",
                  "brew homebrew update upgrade autoremove cleanup paket mac",
                  endpoints=["brew_page", "brew_run", "brew_status"]),
            _tool("release", "release_page", ".DEP", "Build & Deploy",
                  "Build dan upload iOS (App Store Connect) atau build Android lewat script tiap proyek Flutter, dengan progres dan riwayat.", "upload",
                  "build deploy ios android flutter ipa aab testflight app store connect upload release rilis",
                  endpoints=["release_page", "release_projects", "release_credentials", "release_credentials_delete", "release_folder",
                             "release_start", "release_status", "release_cancel"]),
        ],
    },
    {
        "key": "lain",
        "title": "Utilitas Lain",
        "tools": [
            _tool("qr", "qr_page", ".QR", "QR Code Generator", "Bikin QR dari teks/URL, bisa banyak sekaligus.", "qr",
                  "qr code barcode link url"),
            _tool("drive", "drive_downloader_page", ".GDR", "Google Drive Bulk Downloader", "Paste sel berisi link Drive, download & zip semua sekaligus.", "drive",
                  "google drive download unduh link zip"),
        ],
    },
]


def all_tools() -> list[dict]:
    return [t for c in CATEGORIES for t in c["tools"]]


def cross_listed(category_key: str) -> list[dict]:
    """Tools from other categories that are also shown in this category (also_in field)."""
    return [t for t in all_tools() if category_key in t["also_in"]]


# Tools that run commands on the Mac itself (Keychain, Xcode, brew, host folders). In the container they are
# forwarded to the host agent (host_agent.py) instead of running there.
HOST_TOOL_KEYS = ("flutter", "brew", "release")


def host_endpoints() -> set[str]:
    return {e for t in all_tools() if t["key"] in HOST_TOOL_KEYS for e in t["endpoints"]}


def active_tool(endpoint: str | None, args) -> dict | None:
    """The tool matching the current page; those with params (e.g. ?mode=compress) are checked first."""
    if not endpoint:
        return None
    for t in sorted(all_tools(), key=lambda t: -len(t["params"])):
        if endpoint in t["endpoints"] and all(args.get(k) == v for k, v in t["params"].items()):
            return t
    return None


def active_category(endpoint: str | None, tool: dict | None) -> dict | None:
    if tool:
        return next(c for c in CATEGORIES if tool in c["tools"])
    if endpoint == "pdf_utils_page":
        return next(c for c in CATEGORIES if c["key"] == "pdf")
    return None
