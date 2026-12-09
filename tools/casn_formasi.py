"""Data formasi CASN dari API portal SSCASN (BKN): ambil, simpan di cache disk, bandingkan antar sinkron."""
from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from markupsafe import Markup, escape

API_URL = "https://api-rekrutmen.bkn.go.id/portal/api/spf"
CACHE_PATH = Path(__file__).resolve().parent.parent / "cache" / "casn_formasi.json.gz"
BACKUP_DIR = CACHE_PATH.parent.parent / "backup"

# API ini tidak butuh cookie/Origin/Referer; gzip membuat 25 MB turun jadi ~2 MB.
_HEADERS = {"User-Agent": "bimbim-utilities/1.0", "Accept": "application/json", "Accept-Encoding": "gzip"}

_memory: dict = {"stamp": None, "data": None}

# Sinkron itu berat (data 25 MB di sisi BKN), jadi cache yang lebih muda dari ini dianggap segar.
FRESH_FOR = timedelta(hours=24)


def fetch_remote() -> list[dict]:
    try:
        resp = requests.get(API_URL, headers=_HEADERS, timeout=60)
    except requests.RequestException as e:
        raise RuntimeError(f"Gagal menghubungi API BKN: {e}") from e
    if resp.status_code != 200:
        raise RuntimeError(f"API BKN membalas HTTP {resp.status_code}.")
    try:
        body = resp.json()
    except ValueError as e:
        raise RuntimeError("Balasan API BKN bukan JSON yang valid.") from e
    rows = body.get("data") if isinstance(body, dict) else None
    if not isinstance(rows, list) or not rows:
        message = body.get("message", "tanpa pesan") if isinstance(body, dict) else "tanpa pesan"
        raise RuntimeError(f"API BKN tidak mengembalikan data formasi ({message}).")
    if body.get("error"):
        raise RuntimeError(f"API BKN tidak mengembalikan data formasi ({body.get('message', 'tanpa pesan')}).")
    check_rows(rows)
    return rows


def check_rows(rows: list[dict]) -> None:
    if not all(isinstance(r, dict) and r.get("id") for r in rows):
        raise RuntimeError("Bentuk data BKN berubah (baris tanpa id), dibatalkan.")


def diff_rows(old: list[dict] | None, new: list[dict]) -> dict:
    """Banding berdasarkan id: baris baru, hilang, atau berubah isinya."""
    if old is None:
        return {"added": len(new), "removed": 0, "changed": 0, "first": True}
    old_by_id = {r["id"]: r for r in old}
    new_ids = set()
    added = changed = 0
    for r in new:
        new_ids.add(r["id"])
        before = old_by_id.get(r["id"])
        if before is None:
            added += 1
        elif before != r:
            changed += 1
    return {"added": added, "removed": len(old_by_id.keys() - new_ids), "changed": changed, "first": False}


_GEO = re.compile(r"^(Kab\.|Kota|Prov\.|Regional )")


def _enrich(rows: list[dict]) -> None:
    """Rapikan lokasi dan uraian tugas, lalu pecah lokasi jadi `wilayah` (Kab./Kota/Prov./Regional) vs `unit_kerja` (jalur ' | ').

    Hanya di memori: file cache tetap berisi data mentah dari API.
    """
    for r in rows:
        if r.get("jobdesc"):
            r["jobdesc"] = clean_lines(r["jobdesc"])
        loc = r.get("lokasi_formasi")
        if loc:
            loc = _CTRL.sub("", loc)
            loc = LIST_SEP.join(" ".join(part.split()) for part in loc.split("|"))
            r["lokasi_formasi"] = loc
        geo = bool(loc and _GEO.match(loc))
        r["wilayah"] = loc if geo else None
        r["unit_kerja"] = None if geo or not loc else loc


def _read_file() -> dict | None:
    """Isi file cache apa adanya (data mentah), atau None bila belum ada."""
    try:
        with gzip.open(CACHE_PATH, "rt", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def load() -> dict | None:
    """{fetched_at, count, diff, rows} dari cache (baris sudah diperkaya), atau None bila belum pernah sinkron."""
    try:
        stamp = CACHE_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        return None
    if _memory["stamp"] != stamp:
        data = _read_file()
        if data is None:
            return None
        _enrich(data["rows"])
        _memory["data"], _memory["stamp"] = data, stamp
    return _memory["data"]


def is_fresh(data: dict | None) -> bool:
    return bool(data) and datetime.now(timezone.utc) - datetime.fromisoformat(data["fetched_at"]) < FRESH_FOR


def _stamp(value) -> datetime | None:
    """Waktu unduh dari file impor (ISO 8601), atau None bila tidak ada/tidak masuk akal (mis. di masa depan)."""
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return t if t <= datetime.now(timezone.utc) + timedelta(minutes=5) else None


def import_data(raw: bytes) -> dict:
    """Masukkan file hasil skrip ambil-data (JSON `{fetched_at, rows}` atau daftar baris) ke cache.

    Menolak file rusak atau jauh lebih kecil dari cache (kelihatannya tidak lengkap) tanpa mengubah apa pun, dan
    mencadangkan cache lama ke backup/ lebih dulu. Kembalian sama dengan store().
    """
    try:
        body = json.loads(raw)
    except ValueError as e:
        raise RuntimeError("File bukan JSON yang valid.") from e
    rows = body.get("rows") if isinstance(body, dict) else body
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("File tidak berisi daftar formasi.")
    check_rows(rows)
    old = _read_file()
    if old and len(rows) < old["count"] * 0.5:
        n = lambda v: f"{v:,}".replace(",", ".")
        raise RuntimeError(f"File hanya berisi {n(len(rows))} formasi padahal data sekarang {n(old['count'])}; kelihatannya "
                           "tidak lengkap, jadi data lama tidak diubah.")
    if old:  # cadangan bertanggal dari cache yang akan ditimpa; cadangan yang sudah ada tidak pernah ditimpa
        BACKUP_DIR.mkdir(exist_ok=True)
        target = BACKUP_DIR / f"casn_formasi-{old['fetched_at'][:10].replace('-', '')}.json.gz"
        if not target.exists():
            shutil.copy2(CACHE_PATH, target)
    return store(rows, _stamp(body.get("fetched_at")) if isinstance(body, dict) else None)


def sync() -> dict:
    """Ambil data terbaru dari BKN dan simpan lewat store()."""
    return store(fetch_remote())


def store(rows: list[dict], fetched_at: datetime | None = None) -> dict:
    """Simpan baris ke cache dan kembalikan isi cache baru. Dipakai sync() dan impor dari file.

    Gagal di tengah jalan tidak merusak cache lama (tulis ke file sementara lalu os.replace).
    """
    check_rows(rows)
    old = _read_file()  # data mentah, bukan load(): kolom turunan akan membuat semua baris tampak berubah
    data = {
        "fetched_at": (fetched_at or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "count": len(rows),
        "diff": diff_rows(old["rows"] if old else None, rows),
        "rows": rows,
    }
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=CACHE_PATH.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb") as gz:
            gz.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        os.replace(tmp, CACHE_PATH)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    _memory["stamp"] = None  # paksa load() membaca ulang file baru
    return load()


# ---------------------------------------------------------------- skema kolom & operator

LIST_SEP = " | "

# type: text | number | list (dipisah " | ") | flag ('1'/'0'/null) | objects (array of dict)
COLUMNS = [
    {"key": "nama_event", "label": "Event", "type": "text", "facet": True},
    {"key": "instansi", "label": "Instansi", "type": "text", "facet": True},
    {"key": "jenis_pengadaan", "label": "Jenis pengadaan", "type": "text", "facet": True},
    {"key": "jenis_formasi", "label": "Jenis formasi", "type": "text", "facet": True},
    {"key": "jabatan_kode", "label": "Kode jabatan", "type": "text"},
    {"key": "nama_jabatan", "label": "Jabatan", "type": "text", "facet": True},
    {"key": "group_pendidikan", "label": "Jenjang pendidikan", "type": "list", "facet": True},
    {"key": "nama_pendidikan", "label": "Program studi", "type": "list", "facet": True},
    {"key": "wilayah", "label": "Wilayah (Kab./Kota/Prov.)", "type": "text", "facet": True, "derived": True},
    {"key": "unit_kerja", "label": "Unit kerja", "type": "list", "facet": True, "derived": True},
    {"key": "lokasi_formasi", "label": "Lokasi (teks bebas)", "type": "list"},
    {"key": "jumlah", "label": "Kuota", "type": "number"},
    {"key": "usia_min", "label": "Usia min", "type": "number"},
    {"key": "usia_max", "label": "Usia maks", "type": "number"},
    {"key": "penghasilan_min", "label": "Gaji min", "type": "number"},
    {"key": "penghasilan_max", "label": "Gaji maks", "type": "number"},
    {"key": "is_disabilitas", "label": "Disabilitas", "type": "flag"},
    {"key": "is_butuh_str", "label": "Butuh STR", "type": "flag"},
    {"key": "jobdesc", "label": "Uraian tugas", "type": "text"},
    {"key": "persyaratan", "label": "Persyaratan dokumen", "type": "objects"},
]
COLUMN_BY_KEY = {c["key"]: c for c in COLUMNS}

OPERATORS = {
    "text": [("contains", "mengandung kata", 1), ("not_contains", "tidak mengandung kata", 1), ("eq", "sama persis dengan", 1),
             ("startswith", "diawali", 1), ("in", "adalah", 1), ("not_in", "bukan", 1),
             ("empty", "kosong", 0), ("filled", "terisi", 0)],
    "number": [("eq", "=", 1), ("gt", ">", 1), ("gte", "≥", 1), ("lt", "<", 1), ("lte", "≤", 1),
               ("between", "antara", 2), ("empty", "kosong", 0), ("filled", "terisi", 0)],
    "list": [("has_any", "mengandung kata (salah satu)", 1), ("has_all", "mengandung kata (semua)", 1),
             ("has_none", "tidak mengandung kata", 1), ("is_any", "adalah", 1),
             ("is_all", "mencakup semua", 1), ("is_none", "tanpa", 1),
             ("empty", "kosong", 0), ("filled", "terisi", 0)],
    "flag": [("yes", "ya", 0), ("no", "tidak", 0), ("empty", "tidak diketahui", 0)],
    "objects": [("contains", "mengandung teks", 1), ("not_contains", "tidak mengandung teks", 1),
                ("count_gte", "jumlah syarat ≥", 1), ("count_lte", "jumlah syarat ≤", 1)],
}
# Kolom kategori (facet) memakai pilihan dropdown sebagai operator utama; teks bebas jadi cadangan.
DROPDOWN_OPS = {
    "text": [("in", "adalah", 1), ("not_in", "bukan", 1)],
    "list": [("is_any", "adalah", 1), ("is_all", "mencakup semua", 1), ("is_none", "tanpa", 1)],
}
PICK_OPS = {"in", "not_in", "is_any", "is_all", "is_none"}


def operators_for(col: dict) -> list[tuple]:
    base = OPERATORS[col["type"]]
    if not col.get("facet"):
        return base
    drop = DROPDOWN_OPS[col["type"]]
    codes = {c for c, _, _ in drop}
    return drop + [op for op in base if op[0] not in codes]


def _arity(col: dict) -> dict[str, int]:
    """Jumlah nilai tiap operator: 0 = tidak ada, 1 = satu atau lebih, 2 = tepat dua."""
    return {op: n for op, _, n in operators_for(col)}


def _norm(text) -> str:
    return " ".join(str(text).split()).casefold()


def _items(value) -> list[str]:
    return [_norm(s) for s in value.split(LIST_SEP)] if value else []


_NUM = re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")  # sama dengan num() di engine.js: tanpa nan/inf/1_000


def _num(text: str) -> float:
    s = str(text).strip().replace(",", ".", 1)
    if not _NUM.fullmatch(s):
        raise ValueError("bukan angka")
    return float(s)


_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_CTRL = re.compile(r"[\x00-\x08\x0e-\x1f\x7f]")  # sisa karakter kontrol dari sumber (\x02 di jobdesc, \x7f di lokasi)


def plain(text) -> str:
    """Teks tanpa tag HTML (BKN menyisipkan <b> di nama persyaratan), spasi dirapikan. Untuk pencarian dan ekspor."""
    return " ".join(_TAG.sub("", _CTRL.sub("", str(text or ""))).split())  # shortcut: tag dibuang tanpa pengganti spasi, cukup untuk <b>


def rich(text) -> Markup:
    """Untuk tampilan: semua di-escape, hanya <b> dan </b> yang dipulihkan jadi huruf tebal."""
    return Markup(re.sub(r"&lt;(/?)b&gt;", r"<\1b>", str(escape(text or "")), flags=re.I))


def clean_lines(text: str) -> str:
    """Uraian tugas: buang karakter kontrol, rapikan spasi/tab per baris, baris baru dipertahankan."""
    lines = _CTRL.sub("", text).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(" ".join(line.split()) for line in lines).strip()


def _texts(value) -> list[str]:
    """Teks yang bisa dicari pada satu sel: string, atau nama tiap syarat untuk kolom objects."""
    if isinstance(value, list):
        return [plain(p.get("nama")).casefold() for p in value]
    return [str(value).casefold()] if value not in (None, "") else []


def _compile(col: dict, op: str, values: list[str]):
    """Ubah (kolom, operator, nilai) jadi fungsi baris -> bool. ValueError bila nilai angka tidak valid."""
    key, kind = col["key"], col["type"]
    low = [_norm(v) for v in values if v.strip()]
    if op == "empty":
        return lambda r: r.get(key) in (None, "", [])
    if op == "filled":
        return lambda r: r.get(key) not in (None, "", [])

    if kind == "text":
        def text(r):
            return _norm(r[key]) if r.get(key) not in (None, "") else None
        tests = {
            "contains": lambda s: s is not None and any(v in s for v in low),
            "not_contains": lambda s: s is None or not any(v in s for v in low),
            "eq": lambda s: s is not None and s == low[0],
            "startswith": lambda s: s is not None and any(s.startswith(v) for v in low),
            "in": lambda s: s is not None and s in low,
            "not_in": lambda s: s is None or s not in low,
        }
        test = tests[op]
        return lambda r: test(text(r))

    if kind == "number":
        nums = [_num(v) for v in values if str(v).strip()]
        a = nums[0]
        tests = {"eq": lambda n: n == a, "gt": lambda n: n > a, "gte": lambda n: n >= a,
                 "lt": lambda n: n < a, "lte": lambda n: n <= a,
                 "between": lambda n: min(nums[:2]) <= n <= max(nums[:2])}
        test = tests[op]
        return lambda r: r.get(key) is not None and test(r[key])

    if kind == "list":
        def has(r, v, exact):
            return any((i == v) if exact else (v in i) for i in _items(r.get(key)))
        if op == "has_any":
            return lambda r: any(has(r, v, False) for v in low)
        if op == "is_any":
            return lambda r: any(has(r, v, True) for v in low)
        if op == "has_all":
            return lambda r: all(has(r, v, False) for v in low)
        if op == "is_all":
            return lambda r: all(has(r, v, True) for v in low)
        if op == "is_none":
            return lambda r: not any(has(r, v, True) for v in low)
        return lambda r: not any(has(r, v, False) for v in low)  # has_none

    if kind == "flag":
        want = {"yes": "1", "no": "0"}.get(op)
        return (lambda r: r.get(key) == want) if want else (lambda r: r.get(key) is None)

    # objects: persyaratan
    if op in ("count_gte", "count_lte"):
        n = _num(values[0])
        return (lambda r: len(r.get(key) or []) >= n) if op == "count_gte" else (lambda r: len(r.get(key) or []) <= n)
    found = lambda r: any(v in t for t in _texts(r.get(key)) for v in low)
    return found if op == "contains" else (lambda r: not found(r))


def parse_filters(args) -> tuple[list[dict], list[str]]:
    """Baca baris filter dari query string: r0_f=kolom, r0_o=operator, r0_v=nilai (boleh berulang)."""
    indexes = sorted({int(k[1:].split("_")[0]) for k in args.keys()
                      if k.startswith("r") and k.endswith(("_f", "_o", "_v")) and k[1:].split("_")[0].isdigit()})
    filters, warnings = [], []
    for i in indexes:
        field, op = args.get(f"r{i}_f", ""), args.get(f"r{i}_o", "")
        values = [v for v in args.getlist(f"r{i}_v") if v.strip()]
        if not field and not op and not values:
            continue
        col = COLUMN_BY_KEY.get(field)
        if col is None or op not in _arity(col):
            warnings.append(f"Filter #{i + 1} diabaikan: kolom/operator tidak dikenal.")
            continue
        need = _arity(col)[op]
        if len(values) < need:
            continue  # baris belum lengkap: bukan kesalahan
        if need == 2:
            values = values[:2]
        elif need == 0:
            values = []
        try:
            _compile(col, op, values)
        except ValueError:
            warnings.append(f"Filter #{i + 1} diabaikan: nilai harus berupa angka.")
            continue
        filters.append({"field": field, "op": op, "values": values, "idx": i})  # idx: baris query asal, untuk tombol hapus chip
    return filters, warnings


def describe_filter(f: dict) -> str:
    """Satu kalimat pendek untuk chip filter aktif, mis. 'Instansi adalah Kemenkeu, BPK'."""
    col = COLUMN_BY_KEY[f["field"]]
    label = next(l for c, l, _ in operators_for(col) if c == f["op"])
    return " ".join([col["label"].split(" (")[0], label, ", ".join(f["values"])]).strip()


PAGE_SIZES = (25, 50, 100, 200)
SEARCH_KEYS = ("nama_jabatan", "instansi", "lokasi_formasi", "nama_pendidikan")
# Kata terlarang tidak dicocokkan ke prodi: formasi umum menerima ratusan prodi (termasuk "PENDIDIKAN GURU ..."),
# jadi "-guru" tidak boleh ikut membuangnya.
EXCLUDE_KEYS = ("nama_jabatan", "instansi", "lokasi_formasi")


def search_rows(rows: list[dict], q: str, exclude: str = "") -> list[dict]:
    """Pencarian cepat: semua kata biasa (AND) harus ada di jabatan/instansi/lokasi/prodi.

    Kata berawalan "-" di `q`, dan kata di `exclude` (dipisah spasi/koma), membuang baris yang jabatan,
    instansi, atau lokasinya memuat salah satunya. # shortcut: hanya kata, tanpa frasa berkutip.
    """
    words, banned = [], [w for w in _norm(exclude.replace(",", " ")).split()]
    for w in _norm(q).split():
        (banned.append(w[1:]) if w.startswith("-") and len(w) > 1 else words.append(w))
    if not words and not banned:
        return rows
    out = []
    for r in rows:
        if banned:
            low = " ".join(str(r.get(k) or "") for k in EXCLUDE_KEYS).casefold()
            if any(w in low for w in banned):
                continue
        blob = " ".join(str(r.get(k) or "") for k in SEARCH_KEYS).casefold()
        if all(w in blob for w in words):
            out.append(r)
    return out


def apply_filters(rows: list[dict], filters: list[dict]) -> list[dict]:
    """Semua filter harus terpenuhi (AND). # shortcut: loop Python murni, cukup untuk ~10 ribu baris."""
    tests = [_compile(COLUMN_BY_KEY[f["field"]], f["op"], f["values"]) for f in filters]
    return [r for r in rows if all(t(r) for t in tests)]


def sort_rows(rows: list[dict], key: str, desc: bool = False) -> list[dict]:
    col = COLUMN_BY_KEY.get(key)
    if col is None or col["type"] == "objects":
        return rows
    present = [r for r in rows if r.get(key) not in (None, "")]
    missing = [r for r in rows if r.get(key) in (None, "")]
    sort_key = (lambda r: r[key]) if col["type"] == "number" else (lambda r: str(r[key]).casefold())
    return sorted(present, key=sort_key, reverse=desc) + missing  # kosong selalu di akhir


def summary(rows: list[dict]) -> dict:
    return {"count": len(rows), "quota": sum(r.get("jumlah") or 0 for r in rows)}


def _facet_meta(key: str, item: str, depth: int):
    """Pengelompok tambahan untuk chip di dropdown: jenjang prodi, atau tingkat unit kerja."""
    if key == "nama_pendidikan":
        return item.split(" ", 1)[0]
    return depth + 1 if key == "unit_kerja" else None


def facets(rows: list[dict], filters: list[dict] = ()) -> dict[str, list[list]]:
    """Pilihan dropdown per kolom kategori: key -> [[nilai, jumlah, grup], ...], terbanyak dulu.

    Faceted search: tiap kolom dihitung dari baris yang lolos semua filter KECUALI filter kolom itu
    sendiri, jadi pilihan tidak berujung kosong tetapi pilihan lain di kolom yang sama tetap terlihat.
    Nilai yang sedang dipilih selalu ikut walau jumlahnya 0.
    """
    tests = [(f["field"], _compile(COLUMN_BY_KEY[f["field"]], f["op"], f["values"])) for f in filters]
    picked: dict[str, set] = {}
    for f in filters:
        if f["op"] in PICK_OPS:
            picked.setdefault(f["field"], set()).update(_norm(v) for v in f["values"])
    out = {}
    for col in COLUMNS:
        if not col.get("facet"):
            continue
        key = col["key"]
        others = [t for k, t in tests if k != key]
        pool = [r for r in rows if all(t(r) for t in others)] if others else rows
        counts: dict[str, int] = {}
        meta: dict[str, object] = {}
        for r in pool:
            v = r.get(key)
            if not v:
                continue
            for depth, item in enumerate(v.split(LIST_SEP) if col["type"] == "list" else [v]):
                counts[item] = counts.get(item, 0) + 1
                m = _facet_meta(key, item, depth)
                if m is not None and (item not in meta or (key == "unit_kerja" and m < meta[item])):
                    meta[item] = m
        known = {_norm(k) for k in counts}
        for want in picked.get(key, ()):  # pilihan aktif yang kini tidak punya baris
            if want not in known:
                counts[want] = 0
        out[key] = [[k, n, meta.get(k)] for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    return out


def facet_groups(facet_map: dict) -> dict[str, dict]:
    """Chip penyaring untuk dropdown besar: jenjang untuk program studi, tingkat untuk unit kerja."""
    out = {}
    for key, label in (("nama_pendidikan", "Jenjang"), ("unit_kerja", "Tingkat")):
        tally: dict = {}
        for _, n, g in facet_map.get(key, ()):
            if g is not None:
                tally[g] = tally.get(g, 0) + n
        out[key] = {"label": label, "values": sorted(tally, key=lambda g: (-tally[g], str(g))) if key == "nama_pendidikan" else sorted(tally)}
    return out


# ---------------------------------------------------------------- group

# key, label. "unit_induk" = segmen pertama unit kerja (instansi/unit induk), turunan dari `unit_kerja`.
GROUPABLE = [
    ("instansi", "Instansi"), ("nama_jabatan", "Jabatan"), ("jenis_pengadaan", "Jenis pengadaan"),
    ("jenis_formasi", "Jenis formasi"), ("nama_event", "Event"), ("group_pendidikan", "Jenjang pendidikan"),
    ("wilayah", "Wilayah"), ("unit_induk", "Unit kerja (induk)"), ("nama_pendidikan", "Program studi"),
]
GROUP_LABELS = dict(GROUPABLE)
EMPTY_GROUP = "(kosong)"
SAMPLE_SIZE = 10


def _group_labels(key: str, row: dict) -> list[str]:
    if key == "unit_induk":
        v = row.get("unit_kerja")
        found = [v.split(LIST_SEP)[0]] if v else []
    else:
        v = row.get(key)
        found = (v.split(LIST_SEP) if COLUMN_BY_KEY[key]["type"] == "list" else [v]) if v else []
    return found or [EMPTY_GROUP]


def group_rows(rows: list[dict], key: str) -> list[dict]:
    """Kelompokkan per kolom: [{label, count, quota, sample}], terbesar menurut kuota dulu.

    Kolom daftar (jenjang, program studi) memasukkan satu formasi ke tiap kelompok miliknya,
    jadi jumlah antarkelompok bisa melebihi total.
    """
    import heapq
    buckets: dict[str, list[dict]] = {}
    for r in rows:
        for label in _group_labels(key, r):
            buckets.setdefault(label, []).append(r)
    groups = [{"label": label, "count": len(rs), "quota": sum(r.get("jumlah") or 0 for r in rs),
               "sample": heapq.nlargest(SAMPLE_SIZE, rs, key=lambda r: r.get("jumlah") or 0)}
              for label, rs in buckets.items()]
    return sort_groups(groups, "quota", True)


def sort_groups(groups: list[dict], by: str = "quota", desc: bool = True) -> list[dict]:
    keyfn = (lambda g: g["label"].casefold()) if by == "label" else (lambda g: (g[by], g["label"].casefold()))
    ordered = sorted(groups, key=keyfn, reverse=desc)
    return [g for g in ordered if g["label"] != EMPTY_GROUP] + [g for g in ordered if g["label"] == EMPTY_GROUP]  # "(kosong)" selalu di akhir


def drilldown_filter(key: str, label: str) -> dict:
    """Baris filter yang membuka isi satu kelompok (dipakai tautan "Lihat semua")."""
    field = "unit_kerja" if key == "unit_induk" else key
    if label == EMPTY_GROUP:
        return {"field": field, "op": "empty", "values": []}
    op = "is_any" if COLUMN_BY_KEY[field]["type"] == "list" else "in"
    return {"field": field, "op": op, "values": [label]}


# ---------------------------------------------------------------- tandai & catatan

def _marks_path() -> Path:
    return CACHE_PATH.parent / "casn_tertandai.json"


def marks_load() -> dict[str, dict]:
    """{id: {"starred": bool, "note": str}}; berkas di server lokal, bukan di browser."""
    try:
        data = json.loads(_marks_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def marks_set(row_id, starred: bool | None = None, note: str | None = None) -> dict[str, dict]:
    """Ubah bintang dan/atau catatan satu formasi (None = biarkan). Entri kosong dihapus. Tulis atomik."""
    marks = marks_load()
    key = str(row_id)
    cur = marks.get(key, {"starred": False, "note": ""})
    if starred is not None:
        cur["starred"] = bool(starred)
    if note is not None:
        cur["note"] = note.strip()[:500]
    if cur["starred"] or cur["note"]:
        marks[key] = cur
    else:
        marks.pop(key, None)
    path = _marks_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(marks, f, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return marks


# ---------------------------------------------------------------- ekspor

EXPORT_COLUMNS = [c for c in COLUMNS if not c.get("derived")]


def _flat(row: dict) -> list:
    out = []
    for col in EXPORT_COLUMNS:
        v = row.get(col["key"])
        if col["type"] == "objects":
            v = "; ".join(f"{plain(p.get('nama'))}{'' if p.get('mandatory') in (1, '1') else ' (opsional)'}" for p in v or [])
        out.append(v)
    return out


def _csv_bytes(headers: list[str], matrix) -> bytes:
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(headers)
    w.writerows(matrix)
    return buf.getvalue().encode("utf-8-sig")  # BOM supaya Excel membaca UTF-8 dengan benar


def _xlsx_bytes(sheet: str, headers: list[str], matrix) -> bytes:
    import io
    try:
        from openpyxl import Workbook
    except ImportError as e:
        raise RuntimeError("Untuk export .xlsx, install dulu: pip install openpyxl") from e
    bad = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # openpyxl menolak karakter kontrol
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(headers)
    for row_values in matrix:
        ws.append([bad.sub("", v) if isinstance(v, str) else v for v in row_values])
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _export_table(rows: list[dict], marks: dict | None):
    """Header + matriks; bila `marks` diberikan, tambah kolom Ditandai dan Catatan di ujung."""
    headers = [c["label"] for c in EXPORT_COLUMNS]
    if marks is None:
        return headers, (_flat(r) for r in rows)
    extra = lambda r: ["ya" if marks.get(str(r["id"]), {}).get("starred") else "", marks.get(str(r["id"]), {}).get("note", "")]
    return headers + ["Ditandai", "Catatan"], (_flat(r) + extra(r) for r in rows)


def export_csv(rows: list[dict], marks: dict | None = None) -> bytes:
    return _csv_bytes(*_export_table(rows, marks))


def export_xlsx(rows: list[dict], marks: dict | None = None) -> bytes:
    return _xlsx_bytes("Formasi", *_export_table(rows, marks))


def export_groups(groups: list[dict], key: str, fmt: str) -> bytes:
    """Ringkasan kelompok (nama, jumlah formasi, total kuota) sebagai CSV atau XLSX."""
    headers = [GROUP_LABELS[key], "Jumlah formasi", "Total kuota"]
    matrix = [[g["label"], g["count"], g["quota"]] for g in groups]
    return _xlsx_bytes("Ringkasan", headers, matrix) if fmt == "xlsx" else _csv_bytes(headers, matrix)
