from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SUPPORTED_TARGET_FORMATS = ["mp4", "mov", "mkv", "webm", "avi", "flv", "wmv"]

# H.264 and WMV need an even width and height (screen recordings often have neither); players expect yuv420p.
_EVEN = ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]

_FFMPEG_ARGS: dict[str, list[str]] = {
    "mp4": [*_EVEN, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
    "mov": [*_EVEN, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
    "mkv": [*_EVEN, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "192k"],
    "webm": ["-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0", "-c:a", "libopus"],
    "avi": ["-c:v", "mpeg4", "-qscale:v", "5", "-c:a", "libmp3lame", "-b:a", "192k"],
    "flv": ["-c:v", "flv", "-qscale:v", "5", "-c:a", "libmp3lame", "-b:a", "192k"],
    "wmv": [*_EVEN, "-c:v", "wmv2", "-qscale:v", "5", "-c:a", "wmav2"],
}


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def convert_video(input_path: Path, output_path: Path, target_format: str) -> tuple[bool, str]:
    args = _FFMPEG_ARGS.get(target_format.lower())
    if args is None:
        return False, f"Format tujuan '{target_format}' tidak didukung."

    command = ["ffmpeg", "-nostdin", "-i", str(input_path), *args, "-y", str(output_path)]
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        return False, "ffmpeg tidak ditemukan di server."

    if result.returncode != 0:
        return False, (result.stderr or "").strip()[-500:] or "Konversi gagal."
    return True, ""
