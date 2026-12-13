"""Sequential Homebrew update in a background thread; the log is read by polling (same pattern as RegistrationJob)."""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path

# Equivalent to `brew update && brew upgrade -y && brew autoremove && brew cleanup`: stops at the first failing step.
STEPS = [
    ("Perbarui daftar paket", ["update"]),
    ("Upgrade paket", ["upgrade", "-y"]),
    ("Hapus dependensi yatim", ["autoremove"]),
    ("Bersihkan cache lama", ["cleanup"]),
]
BREW_PATHS = ("/opt/homebrew/bin/brew", "/usr/local/bin/brew")
MAX_LINES = 2000


def find_brew() -> str | None:
    found = shutil.which("brew")
    return found or next((p for p in BREW_PATHS if Path(p).is_file()), None)


class BrewJob:
    def __init__(self, steps: list[tuple[str, list[str]]]) -> None:
        self.steps = steps
        self.state = ["pending"] * len(steps)
        self.lines: list[str] = []
        self.dropped = 0  # lines dropped from the front; keeps the `since` index consistent
        self.finished = False
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _add(self, line: str) -> None:
        with self._lock:
            self.lines.append(line.rstrip("\n"))
            if len(self.lines) > MAX_LINES:
                del self.lines[0]
                self.dropped += 1

    def _run(self) -> None:
        env = {**os.environ, "NO_COLOR": "1", "HOMEBREW_NO_AUTO_UPDATE": "1", "HOMEBREW_NO_ENV_HINTS": "1"}
        i = 0
        try:
            for i, (title, argv) in enumerate(self.steps):
                with self._lock:
                    self.state[i] = "running"
                self._add(f"$ {' '.join(argv)}  ({title})")
                try:
                    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            stdin=subprocess.DEVNULL, text=True, errors="replace", env=env)
                    for line in proc.stdout:
                        self._add(line)
                    code = proc.wait()
                except OSError as error:
                    self._add(str(error))
                    code = 1
                with self._lock:
                    self.state[i] = "done" if code == 0 else "failed"
                if code != 0:
                    self._add(f"Berhenti: langkah gagal (kode {code}).")
                    break
        except Exception as error:  # noqa: BLE001 - whatever happens, the job must end so the button is not left locked
            self._add(f"Galat tak terduga: {error}")
            with self._lock:
                self.state[i] = "failed"
        finally:
            with self._lock:
                self.finished = True

    def snapshot(self, since: int = 0) -> dict:
        with self._lock:
            start = max(since - self.dropped, 0)
            return {
                "steps": [{"title": t, "state": s} for (t, _), s in zip(self.steps, self.state)],
                "lines": self.lines[start:],
                "next": self.dropped + len(self.lines),
                "finished": self.finished,
                "ok": self.finished and all(s == "done" for s in self.state),
            }


_job_lock = threading.Lock()
_current: BrewJob | None = None


def start_update(brew: str) -> bool:
    global _current
    with _job_lock:
        if _current is not None and not _current.finished:
            return False
        _current = BrewJob([(title, [brew, *args]) for title, args in STEPS])
        _current.start()
        return True


def status(since: int = 0) -> dict | None:
    with _job_lock:
        job = _current
    return job.snapshot(since) if job else None
