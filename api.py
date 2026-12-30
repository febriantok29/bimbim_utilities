"""JSON API and the host for the new single-page UI (frontend/, served under /next/)."""
from __future__ import annotations

from pathlib import Path

from flask import Blueprint, Response, jsonify, request, send_file, send_from_directory, url_for

import registry
from tools import result_store
from tools.naming import human_size

api_bp = Blueprint("api", __name__)

DIST = Path(__file__).resolve().parent / "frontend" / "dist"

# Tool keys whose page exists in the new UI (route /next/tools/<key>). Empty until tools are migrated one by one.
SPA_TOOLS: set = {"pdf-compress", "pdf-merge", "pdf-split", "pdf-extract", "pdf-rotate", "pdf-delete", "images-to-pdf", "pdf-to-images", "pdf-text", "pdf-info", "markdown-to-pdf",
                  "pdf-sections", "pdf-to-word", "pdf-to-pdfa", "ocr", "label", "pdf-arrange",
                  "image-convert", "image-compress", "remove-bg", "watermark",
                  "video-convert", "csv-merge", "text-to-sheet", "qr", "drive"}


def error(message: str, status: int = 400):
    """Every API failure has this shape; the frontend shows `error` as is."""
    return jsonify({"error": message}), status


def store_file(data: "bytes | Path", name: str, mime: str) -> dict:
    """Keep a generated file in the result store and describe it for the frontend. A path is moved there, not read."""
    size = data.stat().st_size if isinstance(data, Path) else len(data)
    rid = result_store.put(data, name, mime)
    return {
        "id": rid,
        "name": name,
        "size": size,
        "sizeLabel": human_size(size),
        "mime": mime,
        "url": url_for("api.result_get", result_id=rid),
        "downloadUrl": url_for("api.result_get", result_id=rid, download=1),
    }


def _tool_json(tool: dict, category: dict) -> dict:
    return {
        "key": tool["key"],
        "title": tool["title"],
        "desc": tool["desc"],
        "tag": tool["tag"],
        "icon": tool["icon"],
        "keywords": tool["keywords"],
        "group": tool["group"],
        "category": category["key"],
        "alsoIn": tool["also_in"],
        "href": url_for(tool["endpoint"], **tool["params"]),  # the existing page
        "spa": tool["key"] in SPA_TOOLS,
        "host": tool["key"] in registry.HOST_TOOL_KEYS,
    }


@api_bp.get("/api/tools")
def tools():
    return jsonify({
        "categories": [{"key": c["key"], "title": c["title"]} for c in registry.CATEGORIES],
        "tools": [_tool_json(t, c) for c in registry.CATEGORIES for t in c["tools"]],
    })


@api_bp.get("/api/results/<result_id>")
def result_get(result_id: str):
    found = result_store.get(result_id)
    if not found:
        return jsonify({"error": "Hasil tidak ditemukan atau sudah kedaluwarsa."}), 404
    path, name, mime = found
    return send_file(path, mimetype=mime, download_name=name, as_attachment=request.args.get("download") == "1", max_age=0)


@api_bp.delete("/api/results/<result_id>")
def result_delete(result_id: str):
    if not result_store.delete(result_id):
        return jsonify({"error": "Hasil tidak ditemukan."}), 404
    return "", 204


@api_bp.get("/next/", defaults={"path": ""})
@api_bp.get("/next/<path:path>")
def spa(path: str):
    """Built frontend with history fallback: a real file under dist/ if it exists, otherwise index.html."""
    if not (DIST / "index.html").is_file():
        return Response("Frontend belum dibangun. Jalankan ./start.sh lagi (atau build frontend/ dulu).", status=503)
    if path and (DIST / path).is_file():
        return send_from_directory(DIST, path)
    return send_from_directory(DIST, "index.html", max_age=0)
