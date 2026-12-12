"""Build & deploy Flutter projects by running each project's own scripts/build_ios.sh / build_android.sh.

The release logic (Info.plist check, Apple version rule, flutter clean, altool) stays in those scripts. This module
only finds the projects, keeps the App Store Connect Key ID and Issuer ID in the macOS Keychain, runs the script in a
background thread and exposes its log and stages by polling (same pattern as brew_update.BrewJob).

The Key ID / Issuer ID values are never sent to the browser, are masked in the log and are not stored in the history.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from tools.flutter_cache_cleanup import list_projects

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
SETTINGS_FILE = CACHE_DIR / "release-settings.json"
HISTORY_FILE = CACHE_DIR / "release-history.json"
LAST_FILE = CACHE_DIR / "release-last.json"  # result and masked log of the most recent job
RUNNING_FILE = CACHE_DIR / "release-running.json"  # exists only while a job runs; a leftover one means the server died
HISTORY_MAX = 200
MAX_LINES = 4000
PROJECT_LIST_TTL = 120  # seconds; walking the projects folder is the slow part of a scan

PLATFORMS = {
    "ios": {"label": "iOS", "dir": "ios", "script": "scripts/build_ios.sh",
            "state": (".ios_version_name", ".ios_build_number"), "modes": ("prepare", "upload")},
    "android": {"label": "Android", "dir": "android", "script": "scripts/build_android.sh",
                "state": (".android_version_name", ".android_build_number"), "modes": ("aab",)},
}
CLEAN_FLAGS = {"auto": [], "yes": ["--clean"], "no": ["--no-clean"]}
# Status words shown to the user (the internal values are English).
STATUS_LABELS = {"completed": "selesai", "failed": "gagal", "cancelled": "dibatalkan", "stopped": "dihentikan", "interrupted": "terputus"}

KEYCHAIN_SERVICE = "bimbim-utilities.asc"  # overridden by tests so they never touch the real Keychain
KEY_ID_RE = re.compile(r"[A-Za-z0-9]{10}")
ISSUER_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
VERSION_RE = re.compile(r"\d+\.\d+\.\d+")
BUILD_RE = re.compile(r"\d{1,9}")
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
MASK = "••••"


# ---------------- light settings (not secret) ----------------
def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_private(path: Path, data) -> None:
    """Job files hold a project log: keep them readable by this user only."""
    _write_json(path, data)
    os.chmod(path, 0o600)


def default_root() -> Path:
    work = Path.home() / "Data" / "Projects" / "Work"
    return work if work.is_dir() else Path.home()


def get_root() -> tuple[Path, bool]:
    """(base folder, saved folder missing?). When missing (projects were moved), the UI asks for the location again."""
    saved = _read_json(SETTINGS_FILE, {}).get("root")
    if saved and Path(saved).is_dir():
        return Path(saved), False
    return default_root(), bool(saved)


def save_root(path: Path) -> None:
    _write_json(SETTINGS_FILE, {**_read_json(SETTINGS_FILE, {}), "root": str(path)})
    _project_cache.clear()


# ---------------- projects ----------------
def version_gt(a: str, b: str) -> bool:
    """Like version_gt in lib.sh: compare part by part (1.7.10 is lower than 1.8.0)."""
    return [int(x) for x in a.split(".")] > [int(x) for x in b.split(".")]


def _first_line(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip().splitlines()[0] or None
    except (OSError, IndexError):
        return None


_project_cache: dict[str, tuple[float, list[Path]]] = {}


def _projects(root: Path, refresh: bool = False) -> list[Path]:
    """list_projects with a short in-memory cache; only the folder walk is cached, version files are re-read."""
    hit = _project_cache.get(str(root))
    if hit and not refresh and time.time() - hit[0] < PROJECT_LIST_TTL:
        return hit[1]
    found = list_projects(root)
    _project_cache[str(root)] = (time.time(), found)
    return found


def scan(root: Path, platform: str, refresh: bool = False) -> list[dict]:
    cfg = PLATFORMS[platform]
    rows = []
    for project in _projects(root, refresh):
        if not (project / cfg["dir"]).is_dir():
            continue
        script = project / cfg["script"]
        name_file, build_file = (project / "scripts" / s for s in cfg["state"])
        last_name, last_build = _first_line(name_file), _first_line(build_file)
        floor = None
        if platform == "ios":
            pub = re.search(r"^version:\s*(\d+\.\d+\.\d+)", _read_text(project / "pubspec.yaml"), re.M)
            floor = pub.group(1) if pub else "0.0.0"
            if last_name and VERSION_RE.fullmatch(last_name) and version_gt(last_name, floor):
                floor = last_name
        rows.append({
            "name": project.name,
            "path": str(project),
            "has_script": script.is_file(),
            "reason": "" if script.is_file() else f"belum ada {cfg['script']}",
            "last_version": last_name,
            "last_build": last_build,
            "last_time": datetime.fromtimestamp(build_file.stat().st_mtime).strftime("%Y-%m-%d") if build_file.is_file() else None,
            "floor": floor,
        })
    return sorted(rows, key=lambda r: (not r["has_script"], r["name"].lower()))


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


# ---------------- Keychain ----------------
def _kc_read(account: str) -> str | None:
    try:
        out = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", account, "-w"],
                             capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else None


def cred_values() -> tuple[str, str] | None:
    """Only used when a job starts; the values go into the child process env and never leave the server."""
    key, issuer = _kc_read("key-id"), _kc_read("issuer-id")
    return (key, issuer) if key and issuer else None


def cred_status() -> dict:
    """Booleans only: the real values are never returned."""
    key, issuer = _kc_read("key-id"), _kc_read("issuer-id")
    p8 = bool(key) and (Path.home() / ".appstoreconnect" / "private_keys" / f"AuthKey_{key}.p8").is_file()
    return {"key_id": bool(key), "issuer_id": bool(issuer), "p8": p8}


def cred_save(key_id: str = "", issuer_id: str = "") -> None:
    """Save or replace. A blank field means 'keep the old value', so one value can be edited on its own."""
    key_id, issuer_id = key_id.strip(), issuer_id.strip()
    if key_id and not KEY_ID_RE.fullmatch(key_id):
        raise ValueError("Key ID harus 10 huruf/angka.")
    if issuer_id and not ISSUER_RE.fullmatch(issuer_id):
        raise ValueError("Issuer ID harus berbentuk UUID (8-4-4-4-12).")
    new = [(acct, value) for acct, value in (("key-id", key_id), ("issuer-id", issuer_id)) if value]
    if not new:
        raise ValueError("Isi Key ID, Issuer ID, atau keduanya.")
    # Commands go through the stdin of `security -i`, not argv, so the values do not show up in the process list.
    commands = "".join(f"add-generic-password -U -s {KEYCHAIN_SERVICE} -a {acct} -w {value}\n" for acct, value in new)
    try:
        out = subprocess.run(["security", "-i"], input=commands, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Tidak bisa menulis ke Keychain.") from None
    if out.returncode != 0:
        raise ValueError("Keychain menolak penyimpanan. Coba lagi.")
    missing = [label for acct, label in (("key-id", "Key ID"), ("issuer-id", "Issuer ID")) if not _kc_read(acct)]
    if missing:
        raise ValueError(f"Tersimpan, tapi {' dan '.join(missing)} belum diisi. Isi juga supaya bisa dipakai.")


def cred_clear() -> None:
    for acct in ("key-id", "issuer-id"):
        subprocess.run(["security", "delete-generic-password", "-s", KEYCHAIN_SERVICE, "-a", acct],
                       capture_output=True, timeout=15)


# ---------------- history & notifications ----------------
def history(limit: int = 30) -> list[dict]:
    return _read_json(HISTORY_FILE, [])[:limit]


def _record(entry: dict) -> None:
    _write_json(HISTORY_FILE, [entry, *_read_json(HISTORY_FILE, [])][:HISTORY_MAX])


def _notify(title: str, text: str) -> None:
    # The text is passed as osascript arguments (not spliced into the script) so a project name cannot inject anything.
    try:
        subprocess.run(["osascript", "-e", "on run argv", "-e", "display notification (item 1 of argv) with title (item 2 of argv)",
                        "-e", "end run", text, title], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass


# ---------------- job ----------------
class ReleaseJob:
    def __init__(self, argv, cwd, env, answers, secrets, meta, stop_on_plist):
        self.argv, self.cwd, self.env, self.answers = argv, cwd, env, answers
        self.secrets = [s for s in secrets if s]
        self.meta = meta  # project name, platform, mode, version, build: for the UI and history (no secrets)
        self.stop_on_plist = stop_on_plist
        self.steps: list[dict] = []
        self.lines: list[str] = []
        self.dropped = 0
        self.status = "running"
        self.cause = ""
        self.finished = False
        self.started = time.time()
        self.ended: float | None = None
        self._cause_lines: list[str] | None = None
        self._plist_warned = False
        self._stopped: str | None = None
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def mask(self, line: str) -> str:
        for secret in self.secrets:
            line = line.replace(secret, MASK)
        return line

    def _add(self, line: str) -> None:
        with self._lock:
            self.lines.append(line)
            if len(self.lines) > MAX_LINES:
                del self.lines[0]
                self.dropped += 1

    def _set_current(self, state: str) -> None:
        with self._lock:
            if self.steps and self.steps[-1]["state"] == "running":
                self.steps[-1]["state"] = state

    def _handle(self, raw: str) -> None:
        line = self.mask(ANSI_RE.sub("", raw).rstrip())
        self._add(line)
        if line.startswith("==> "):
            title = line[4:].strip()
            self._set_current("done")
            if not title.startswith("Selesai"):
                with self._lock:
                    self.steps.append({"title": title, "state": "running"})
            return
        if line.startswith("BERHENTI:"):
            self._cause_lines = [line[len("BERHENTI:"):].strip()]
        elif self._cause_lines is not None:
            if line.startswith("Jangan tutup terminal"):
                self.cause = "\n".join(l for l in self._cause_lines if l)
                self._cause_lines = None
            else:
                self._cause_lines.append(line)
        if "Info.plist belum memuat deskripsi izin" in line:
            self._plist_warned = True
        if self._plist_warned and "Apple menolak upload tanpa deskripsi izin" in line and self.stop_on_plist:
            self.cause = "Info.plist belum memuat deskripsi izin yang dibutuhkan plugin (daftar ada di log). Lengkapi dulu, atau ulangi dengan 'Lanjut meski ada peringatan'."
            self._signal("plist", f"Dihentikan otomatis sebelum build: {self.cause}")

    def _signal(self, reason: str, message: str) -> None:
        self._stopped = reason
        self._add(message)
        proc = self._proc
        if proc is None or proc.poll() is not None:
            return
        self._kill(signal.SIGTERM)
        threading.Timer(8, lambda: proc.poll() is None and self._kill(signal.SIGKILL)).start()

    def _kill(self, sig: int) -> None:
        try:
            os.killpg(self._proc.pid, sig)  # the whole group: child flutter/xcodebuild/pod processes stop too
        except (ProcessLookupError, PermissionError, AttributeError):
            pass

    def cancel(self) -> None:
        if not self.finished:
            self._signal("cancel", "Dibatalkan oleh pengguna.")

    def _run(self) -> None:
        code = 1
        try:
            self._proc = subprocess.Popen(self.argv, cwd=self.cwd, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
            if self._stopped:  # Cancel was pressed before the process existed: the earlier signal had no target
                self._kill(signal.SIGTERM)
            self._keep_awake()
            try:
                _write_private(RUNNING_FILE, {"meta": self.meta, "started": self.started, "server_pid": os.getpid(),
                                              "script_pid": self._proc.pid})
            except OSError:
                pass
            try:
                self._proc.stdin.write("".join(f"{a}\n" for a in self.answers))
                self._proc.stdin.close()
            except OSError:
                pass
            for raw in self._proc.stdout:
                self._handle(raw)
            code = self._proc.wait()
        except OSError as error:
            self._add(f"Tidak bisa menjalankan script: {error}")
        except Exception as error:  # noqa: BLE001 - whatever happens, the job must end so the button is not left locked
            self._add(f"Galat tak terduga: {error}")
        finally:
            self._finish(code)

    def _keep_awake(self) -> None:
        # `caffeinate -w` blocks idle sleep until the script exits, then quits by itself. Closing the lid still sleeps the Mac.
        try:
            subprocess.Popen(["caffeinate", "-is", "-w", str(self._proc.pid)], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass

    def _finish(self, code: int) -> None:
        if self._stopped == "cancel":
            status = "cancelled"
        elif self._stopped == "plist":
            status = "stopped"
        else:
            status = "completed" if code == 0 else "failed"
        self._set_current("done" if status == "completed" else "failed")
        if status == "failed" and not self.cause:
            self.cause = f"Script berhenti dengan kode {code}. Lihat log untuk sebabnya."
        with self._lock:
            self.status, self.ended = status, time.time()
        try:
            # Written before `finished` flips, so a page reload right after the job ends already lists it.
            _record({"time": datetime.now().isoformat(timespec="seconds"), "project": self.meta["project"],
                     "platform": self.meta["platform"], "mode": self.meta["mode"], "version": self.meta.get("version"),
                     "build": self.meta.get("build"), "status": status, "duration": int(self.ended - self.started)})
            _write_private(LAST_FILE, {**self.snapshot(0), "finished": True, "dropped": self.dropped})
            RUNNING_FILE.unlink(missing_ok=True)
        except OSError:
            pass
        finally:
            _project_cache.clear()  # the build changed version files; the next scan should look again
            with self._lock:
                self.finished = True
        if self.meta.get("notify", True):
            ver = f" {self.meta['version']}+{self.meta['build']}" if self.meta.get("version") else ""
            _notify(f"Build & Deploy: {STATUS_LABELS[status]}", f"{self.meta['project']} {self.meta['platform_label']}{ver}")

    def snapshot(self, since: int = 0) -> dict:
        with self._lock:
            start = max(since - self.dropped, 0)
            end = self.ended or time.time()
            return {
                "meta": self.meta, "steps": [dict(s) for s in self.steps], "lines": self.lines[start:],
                "next": self.dropped + len(self.lines), "finished": self.finished, "status": self.status,
                "cause": self.cause, "elapsed": int(end - self.started),
            }


_job_lock = threading.Lock()
_current: ReleaseJob | None = None


def prepare(platform: str, root: Path, path: str, mode: str, clean: str, deep: bool,
            version: str, build: str, allow_plist: bool) -> ReleaseJob:
    """Validate all browser input and build the job. A ValueError carries a message that is safe to show."""
    cfg = PLATFORMS.get(platform)
    if not cfg:
        raise ValueError("Platform tidak dikenal.")
    project = next((p for p in scan(root, platform) if p["path"] == path), None)
    if not project:
        raise ValueError("Proyek tidak ada di daftar. Muat ulang halaman.")
    if not project["has_script"]:
        raise ValueError(f"Proyek ini {project['reason']}.")
    if mode not in cfg["modes"] or clean not in CLEAN_FLAGS:
        raise ValueError("Pilihan mode atau clean tidak valid.")
    publish = mode == "upload"
    needs_version = publish or platform == "android"
    if needs_version:
        if not VERSION_RE.fullmatch(version):
            raise ValueError("Nama versi harus x.y.z (contoh 1.8.2).")
        if not BUILD_RE.fullmatch(build):
            raise ValueError("Nomor build harus angka bulat.")
        if platform == "ios" and not version_gt(version, project["floor"]):
            raise ValueError(f"Nama versi harus lebih tinggi dari {project['floor']}; Apple menolak yang sama atau lebih rendah.")
    env = {**os.environ, "NO_COLOR": "1"}
    secrets: list[str] = []
    if publish:
        creds = cred_values()
        if not creds:
            raise ValueError("Isi Key ID dan Issuer ID App Store Connect dulu.")
        if not (Path.home() / ".appstoreconnect" / "private_keys" / f"AuthKey_{creds[0]}.p8").is_file():
            raise ValueError("Berkas .p8 tidak ditemukan di ~/.appstoreconnect/private_keys/ untuk Key ID yang tersimpan.")
        env["APP_STORE_CONNECT_KEY_ID"], env["APP_STORE_CONNECT_ISSUER_ID"] = creds
        secrets = list(creds)
    flags = [*(["--publish"] if publish else []), *(["--deep"] if deep and platform == "ios" else []), *CLEAN_FLAGS[clean]]
    meta = {"project": project["name"], "platform": platform, "platform_label": cfg["label"], "mode": mode,
            "version": version if needs_version else None, "build": build if needs_version else None,
            # what the form held (no secrets), so "Coba lagi" still works after a reload
            "retry": {"path": path, "name": project["name"], "mode": mode, "clean": clean, "deep": deep,
                      "allow_plist": allow_plist, "version": version, "build": build}}
    return ReleaseJob(["bash", str(Path(path) / cfg["script"]), *flags], path, env,
                      [version, build] if needs_version else [], secrets, meta,
                      stop_on_plist=publish and not allow_plist)


def start(job: ReleaseJob) -> bool:
    global _current
    with _job_lock:
        if _current is not None and not _current.finished:
            return False
        _current = job
        job.start()
        return True


def _pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def _recover_interrupted() -> None:
    """A leftover running marker with no live job means the server stopped mid-build: record it as interrupted."""
    with _job_lock:
        if _current is not None and not _current.finished:
            return
        marker = _read_json(RUNNING_FILE, None)
        if marker is None:
            return
        RUNNING_FILE.unlink(missing_ok=True)
    meta = marker.get("meta") or {}
    cause = "Server berhenti saat build berjalan, jadi hasilnya tidak diketahui."
    if _pid_alive(marker.get("script_pid")):
        cause += f" Script (PID {marker['script_pid']}) mungkin masih berjalan; hentikan manual bila perlu."
    try:
        _record({"time": datetime.now().isoformat(timespec="seconds"), "project": meta.get("project", "?"),
                 "platform": meta.get("platform", "?"), "mode": meta.get("mode", "?"), "version": meta.get("version"),
                 "build": meta.get("build"), "status": "interrupted", "duration": 0})
        _write_private(LAST_FILE, {"meta": meta, "steps": [], "lines": [cause], "next": 1, "dropped": 0, "finished": True,
                                   "status": "interrupted", "cause": cause, "elapsed": 0})
    except OSError:
        pass


def is_running() -> bool:
    _recover_interrupted()
    with _job_lock:
        return _current is not None and not _current.finished


def status(since: int = 0) -> dict | None:
    """The live job, else the saved result of the last one (finished), else None."""
    _recover_interrupted()
    with _job_lock:
        job = _current
    if job:
        return job.snapshot(since)
    saved = _read_json(LAST_FILE, None)
    if not saved:
        return None
    dropped = saved.get("dropped", 0)
    return {**saved, "lines": saved.get("lines", [])[max(since - dropped, 0):]}


def cancel() -> bool:
    with _job_lock:
        job = _current
    if job is None or job.finished:
        return False
    job.cancel()
    return True
