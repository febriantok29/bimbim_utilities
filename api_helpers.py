"""Parts shared by the JSON APIs (api_pdf.py, api_image.py, api_data.py)."""
from __future__ import annotations

import mimetypes
import shutil
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

from flask import request

from api import store_file
from tools.naming import output_filename, safe_filename


class Problem(Exception):
    """A user-facing failure: the message is shown as is."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


@contextmanager
def workdir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


def zip_of(paths, name: str) -> dict:
    with workdir() as d:
        out = d / "out.zip"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in paths:
                video = (mimetypes.guess_type(p.name)[0] or "").startswith("video/")  # already compressed: only costs time
                z.write(p, p.name, zipfile.ZIP_STORED if video else None)
        return store_file(out, name, "application/zip")


def unique_names(names):
    """Same-named uploads must not overwrite each other: the second a.png becomes a-2.png."""
    out: list = []
    for name in names:
        candidate, n = name, 1
        while candidate in out:
            n += 1
            candidate = f"{Path(name).stem}-{n}{Path(name).suffix}"
        out.append(candidate)
    return out


def convert_each(convert, zip_base: str) -> dict:
    """Run convert(upload, workdir) -> (bytes or path, name suffix, mime) on every uploaded file. One bad file does not lose the
    others: it is reported in `failed`. Only when nothing worked is it an error."""
    uploads = [f for f in request.files.getlist("files") if f.filename]
    if not uploads:
        raise Problem("Pilih minimal 1 file.")
    custom = request.form.get("filename", "")
    done, failed = [], []  # done: (output name, mime, path)
    with workdir() as d:
        out_dir = d / "out"
        out_dir.mkdir()
        for i, f in enumerate(uploads):
            work = d / str(i)
            work.mkdir()
            try:
                data, suffix, mime = convert(f, work)
            except Problem as e:
                failed.append({"name": f.filename, "error": str(e)})
                continue
            names = [n for n, _, _ in done]
            name = unique_names([*names, f"{safe_filename(Path(f.filename).stem)}{suffix}"])[-1]
            if isinstance(data, Path):
                shutil.move(str(data), out_dir / name)
            else:
                (out_dir / name).write_bytes(data)
            done.append((name, mime, out_dir / name))
        if not done:
            raise Problem(" ".join(f"{x['name']}: {x['error']}" for x in failed))
        paths = [p for _, _, p in done]
        if len(done) == 1 and custom.strip():
            done = [(output_filename(custom, "", paths[0].suffix.lstrip(".")), done[0][1], paths[0])]
        zipped = zip_of(paths, output_filename(custom, zip_base, "zip")) if len(done) > 1 else None  # before the files are moved
        return {
            "files": [store_file(p, name, mime) for name, mime, p in done],
            "zip": zipped,
            "failed": failed,
        }
