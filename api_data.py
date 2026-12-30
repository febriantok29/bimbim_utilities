"""JSON API for the video, bank data, QR and Google Drive tools of the new UI."""
from __future__ import annotations

import json
import mimetypes
from io import BytesIO
from pathlib import Path

from flask import Blueprint, jsonify, request

from api import error, store_file
from api_helpers import Problem, convert_each, workdir, zip_of
from tools import csv_merger, drive_downloader, qr_generator, text_to_spreadsheet, video_converter
from tools.naming import output_filename, slugify

api_data_bp = Blueprint("api_data", __name__, url_prefix="/api/data")

VIDEO_MIMES = {"mp4": "video/mp4", "mov": "video/quicktime", "mkv": "video/x-matroska", "webm": "video/webm",
               "avi": "video/x-msvideo", "flv": "video/x-flv", "wmv": "video/x-ms-wmv"}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PREVIEW_ROWS = 50
MAX_QR = 100
MAX_LINKS = 200


@api_data_bp.errorhandler(Problem)
def _problem(e: Problem):
    return error(str(e), e.status)


@api_data_bp.post("/video")
def video():
    target = request.form.get("target", "mp4").lower()
    if target not in video_converter.SUPPORTED_TARGET_FORMATS:
        raise Problem("Format tujuan tidak dikenal.")
    if not video_converter.ffmpeg_available():
        raise Problem("ffmpeg belum terpasang. Pasang: brew install ffmpeg")

    def one(f, d):
        src, out = d / "source", d / f"out.{target}"
        f.save(src)
        ok, message = video_converter.convert_video(src, out, target)
        src.unlink()  # free the space before the next file
        if not ok:
            raise Problem(f"Gagal dikonversi ({message.splitlines()[-1]}).")
        return out, f".{target}", VIDEO_MIMES[target]

    return jsonify(convert_each(one, f"video-ke-{target}"))


@api_data_bp.post("/csv-merge")
def csv_merge():
    uploads = [f for f in request.files.getlist("files") if f.filename]
    if not uploads:
        raise Problem("Pilih minimal 1 file CSV.")
    frames, failed = [], []
    for f in uploads:
        try:
            frames.append(csv_merger.read_statement(BytesIO(f.read())))
        except ValueError as e:
            failed.append({"name": f.filename, "error": str(e)})
    if not frames:
        raise Problem(" ".join(f"{x['name']}: {x['error']}" for x in failed))
    merged = csv_merger.merge_statements(frames)
    name = output_filename(request.form.get("filename", ""), "mutasi-gabungan", "csv")
    return jsonify({
        "files": [store_file(merged.to_csv(index=False).encode(), name, "text/csv")],
        "failed": failed,
        "columns": list(merged.columns),
        "rows": merged.head(PREVIEW_ROWS).values.tolist(),
        "total": len(merged),
    })


@api_data_bp.post("/text-to-sheet")
def text_to_sheet():
    records, problems = text_to_spreadsheet.parse_transactions(request.form.get("text", ""))
    if not records:
        raise Problem("Tidak ada transaksi yang bisa dibaca. " + " ".join(problems))
    custom = request.form.get("filename", "")
    with workdir() as d:
        csv_path, xlsx_path = d / "out.csv", d / "out.xlsx"
        text_to_spreadsheet.export_csv(records, csv_path)
        text_to_spreadsheet.export_xlsx(records, xlsx_path)
        files = [store_file(xlsx_path, output_filename(custom, "transaksi", "xlsx"), XLSX),
                 store_file(csv_path, output_filename(custom, "transaksi", "csv"), "text/csv")]
    return jsonify({
        "files": files,
        "problems": problems,
        "columns": ["Tanggal", "Inisial", "Keterangan", "Nominal", "Tipe"],
        "rows": [[r["date"], r["initial"], r["description"], r["amount_raw"], r["type"]] for r in records],
        "total": len(records),
    })


@api_data_bp.post("/qr")
def qr():
    lines = [line.strip() for line in request.form.get("text", "").splitlines() if line.strip()]
    if not lines:
        raise Problem("Isi teks atau link dulu.")
    if len(lines) > MAX_QR:
        raise Problem(f"Maksimal {MAX_QR} QR sekali proses.")
    custom = request.form.get("filename", "")
    logo, upload = None, request.files.get("logo")
    with workdir() as d:
        if upload and upload.filename:
            logo_path = d / f"logo{Path(upload.filename).suffix}"
            upload.save(logo_path)
            try:
                logo = qr_generator.load_logo(str(logo_path), request.form.get("color", "1") == "1")
            except ValueError as e:
                raise Problem(str(e)) from e
        outs = []
        for i, text in enumerate(lines, start=1):
            out = d / f"{i:02d}_{slugify(text)}.png"
            try:
                qr_generator.build_qr(text, logo).save(out)
            except ValueError as e:
                raise Problem(f"Baris {i}: {e}") from e
            outs.append(out)
        zipped = zip_of(outs, output_filename(custom, "qrcodes", "zip")) if len(outs) > 1 else None
        names = [o.name for o in outs] if zipped else [output_filename(custom, f"{slugify(lines[0])}_qr", "png")]
        return jsonify({"files": [store_file(o, n, "image/png") for o, n in zip(outs, names)], "zip": zipped})


@api_data_bp.post("/drive")
def drive():
    """`links` is a JSON list of {url, label}: only the links of what was pasted, not the pasted text itself."""
    try:
        links = [(str(x["url"]), str(x.get("label") or "")) for x in json.loads(request.form.get("links", "[]"))]
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        raise Problem("Daftar link tidak valid.") from e
    if not links:
        raise Problem("Tempel minimal 1 link Google Drive.")
    if len(links) > MAX_LINKS:
        raise Problem(f"Maksimal {MAX_LINKS} link sekali proses.")
    wanted, failed = {}, []
    for url, label in links:
        file_id = drive_downloader.extract_file_id(url)
        if file_id:
            wanted.setdefault(file_id, {"file_id": file_id, "label": label or file_id})
        else:
            failed.append({"name": label or url, "error": "Bukan link file Drive (folder dan Google Docs/Sheets belum didukung)."})
    with workdir() as d:
        results = drive_downloader.download_all(list(wanted.values()), d)
        failed += [{"name": r["label"], "error": r["error"]} for r in results if not r["ok"]]
        paths = [r["path"] for r in results if r["ok"]]
        if not paths:
            raise Problem(" ".join(f"{x['name']}: {x['error']}" for x in failed))
        zipped = zip_of(paths, output_filename(request.form.get("filename", ""), "drive_files", "zip")) if len(paths) > 1 else None
        files = [store_file(p, p.name, mimetypes.guess_type(p.name)[0] or "application/octet-stream") for p in paths]
    return jsonify({"files": files, "zip": zipped, "failed": failed})
