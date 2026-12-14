"""Rust 분석 엔진(asm_engine.exe) 실행 래퍼."""

import json
import logging
import subprocess
import sys
from pathlib import Path

from models.note import Note

log = logging.getLogger(__name__)


def _root() -> Path:
    """소스 실행/PyInstaller EXE 양쪽에서 리소스 루트."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", "."))
    return Path(__file__).resolve().parent.parent


ROOT = _root()
ENGINE = ROOT / "bin" / "asm_engine.exe"


def engine_exists() -> bool:
    return ENGINE.exists()


def _run(args: list[str]) -> None:
    cmd = [str(ENGINE)] + args
    log.info("엔진 실행: %s", " ".join(args))
    r = subprocess.run(
        cmd, capture_output=True, text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode != 0:
        raise RuntimeError(f"엔진 오류: {r.stderr.strip()[-400:]}")
    for line in r.stderr.splitlines():
        log.info("engine: %s", line)


def run_f0(
    wav: str,
    pitch_out: str,
    fmin: float | None = None,
    fmax: float | None = None,
    frame: int | None = None,
) -> None:
    """F0 추출: wav → pitch.json. 프리셋 파라미터 지원."""
    if not engine_exists():
        raise RuntimeError(f"엔진 없음: {ENGINE}")
    args = ["f0", "--in", wav, "--out", pitch_out]
    if fmin is not None:
        args += ["--fmin", str(fmin)]
    if fmax is not None:
        args += ["--fmax", str(fmax)]
    if frame is not None:
        args += ["--frame", str(frame)]
    _run(args)


def run_boundary(
    wav: str, pitch: str, notes_out: str,
    min_note_ms: float = 80.0,
) -> list[Note]:
    """경계 검출: pitch.json → notes_raw.json → Note 목록."""
    _run([
        "boundary", "--wav", wav, "--pitch", pitch,
        "--out", notes_out,
        "--min-note-ms", str(min_note_ms),
    ])
    return load_notes(notes_out)


def load_notes(path: str) -> list[Note]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return [Note.from_dict(d) for d in data.get("notes", [])]


def run_tempo(wav: str, rhythm_out: str) -> dict:
    """BPM/비트 추정: wav → rhythm.json → dict 반환."""
    _run(["tempo", "--in", wav, "--out", rhythm_out])
    with open(rhythm_out, encoding="utf-8") as f:
        return json.load(f)


def run_onset(wav: str, onset_out: str) -> list[float]:
    """드럼 온셋 검출: wav → onsets.json → 시각 목록."""
    _run(["onset", "--in", wav, "--out", onset_out])
    with open(onset_out, encoding="utf-8") as f:
        return json.load(f).get("onsets", [])
