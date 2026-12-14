"""Rust 분석 엔진(asm_engine.exe) 실행 래퍼."""

import json
import logging
import subprocess
import sys
import atexit
import threading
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
_daemon_lock = threading.Lock()
_daemons: dict[int, subprocess.Popen] = {}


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


def _daemon_args(args: list[str]) -> dict[str, str]:
    opts: dict[str, str] = {}
    i = 1
    while i < len(args):
        key = args[i]
        if key.startswith("--") and i + 1 < len(args):
            opts[key[2:]] = args[i + 1]
            i += 2
        else:
            i += 1
    return opts


def _get_daemon() -> subprocess.Popen:
    thread_id = threading.get_ident()
    with _daemon_lock:
        daemon = _daemons.get(thread_id)
        if daemon is not None and daemon.poll() is None:
            return daemon
        daemon = subprocess.Popen(
            [str(ENGINE), "serve"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        _daemons[thread_id] = daemon
        return daemon


def _run_persistent(args: list[str]) -> None:
    if not engine_exists():
        raise RuntimeError(f"엔진 없음: {ENGINE}")
    daemon = _get_daemon()
    request = {
        "cmd": args[0],
        "opts": _daemon_args(args),
    }
    try:
        if daemon.stdin is None or daemon.stdout is None:
            raise RuntimeError("Rust 엔진 데몬 입출력이 초기화되지 않았습니다")
        daemon.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        daemon.stdin.flush()
        response_line = daemon.stdout.readline()
    except (BrokenPipeError, OSError) as exc:
        raise RuntimeError(f"Rust 엔진 데몬 오류: {exc}") from exc
    if not response_line:
        raise RuntimeError("Rust 엔진 데몬 응답이 없습니다")
    try:
        response = json.loads(response_line)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Rust 엔진 데몬 응답 오류: {response_line.strip()}") from exc
    if not response.get("ok"):
        raise RuntimeError(f"엔진 오류: {response.get('error', '알 수 없는 오류')}")
    log.info("엔진 데몬 실행: %s", " ".join(args))


def _close_daemons() -> None:
    with _daemon_lock:
        for daemon in _daemons.values():
            try:
                if daemon.stdin is not None:
                    daemon.stdin.close()
                if daemon.poll() is None:
                    try:
                        daemon.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        daemon.terminate()
                        daemon.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                log.exception("Rust 엔진 데몬 종료 실패")
            finally:
                if daemon.stdout is not None:
                    daemon.stdout.close()
        _daemons.clear()


atexit.register(_close_daemons)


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
    _run_persistent(args)


def run_boundary(
    wav: str, pitch: str, notes_out: str,
    min_note_ms: float = 80.0,
) -> list[Note]:
    """경계 검출: pitch.json → notes_raw.json → Note 목록."""
    _run_persistent([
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
    _run_persistent(["tempo", "--in", wav, "--out", rhythm_out])
    with open(rhythm_out, encoding="utf-8") as f:
        return json.load(f)


def run_batch(
    wav: str,
    pitch_out: str,
    notes_out: str,
    rhythm_out: str,
    tempo_wav: str | None = None,
) -> list[Note]:
    """F0 + Boundary + Tempo를 단일 Rust 프로세스로 실행."""
    args = [
        "batch",
        "--in", wav,
        "--pitch", pitch_out,
        "--notes", notes_out,
        "--rhythm", rhythm_out,
    ]
    if tempo_wav:
        args += ["--tempo", tempo_wav]
    _run_persistent(args)
    return load_notes(notes_out)


def run_onset(wav: str, onset_out: str) -> list[float]:
    """드럼 온셋 검출: wav → onsets.json → 시각 목록."""
    _run_persistent(["onset", "--in", wav, "--out", onset_out])
    with open(onset_out, encoding="utf-8") as f:
        return json.load(f).get("onsets", [])
