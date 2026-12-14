"""오디오 로드 · 모노 변환 · 16kHz 다운샘플 (저사양 최적화)."""

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

log = logging.getLogger(__name__)

ANALYSIS_SR = 16000
SF_EXTS = {".wav", ".flac", ".ogg", ".aiff", ".aif"}


def load_for_analysis(src: str, out_wav: str) -> int:
    """음원을 모노 16kHz 분석용 WAV로 변환 저장.

    반환: 샘플 수. 실패 시 RuntimeError.
    """
    path = Path(src)
    if not path.exists():
        raise RuntimeError(f"파일 없음: {src}")

    if path.suffix.lower() in SF_EXTS:
        data, sr = sf.read(str(path), dtype="float32")
    else:
        data, sr = _load_via_ffmpeg(path)

    if data.ndim > 1:
        data = data.mean(axis=1)

    if sr != ANALYSIS_SR:
        g = np.gcd(int(sr), ANALYSIS_SR)
        data = resample_poly(
            data, ANALYSIS_SR // g, int(sr) // g
        ).astype("float32")

    peak = float(np.max(np.abs(data))) if len(data) else 0.0
    if peak > 0:
        data = data * (0.9 / max(peak, 0.9))

    sf.write(out_wav, data, ANALYSIS_SR, subtype="PCM_16")
    log.info("분석용 WAV 저장: %s (%d samples)", out_wav, len(data))
    return len(data)


def _find_ffmpeg() -> str | None:
    env_ff = os.environ.get("FFMPEG", "").strip()
    if env_ff and Path(env_ff).is_file():
        return env_ff
    app_root = Path(__file__).resolve().parent.parent
    candidates = (
        app_root / "bin" / "ffmpeg.exe",
        app_root / "ffmpeg" / "bin" / "ffmpeg.exe",
        app_root / "ffmpeg" / "ffmpeg-8.1-full_build" / "bin" / "ffmpeg.exe",
        app_root.parent / "video translator.gemma4" / "ffmpeg" / "ffmpeg-8.1-full_build" / "bin" / "ffmpeg.exe",
    )
    for c in candidates:
        if c.is_file():
            return str(c)
    return shutil.which("ffmpeg")


def _load_via_pyav(path: Path):
    import av

    container = av.open(str(path))
    stream = container.streams.audio[0]
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=ANALYSIS_SR)
    chunks = []
    for frame in container.decode(stream):
        for res in resampler.resample(frame):
            chunks.append(res.to_ndarray().reshape(-1))
    container.close()
    if not chunks:
        return np.zeros(0, dtype=np.float32), ANALYSIS_SR
    return np.concatenate(chunks).astype(np.float32, copy=False), ANALYSIS_SR


def _load_via_ffmpeg(path: Path):
    """mp3/m4a 등은 로컬 ffmpeg 또는 PyAV로 변환 후 로드."""
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        try:
            return _load_via_pyav(path)
        except Exception:
            pass
        raise RuntimeError(
            f"{path.suffix} 형식은 ffmpeg 필요 (미설치). "
            "WAV/FLAC/OGG를 사용하거나 bin/ffmpeg.exe를 배치하세요."
        )
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "tmp.wav"
        cmd = [
            ffmpeg, "-y", "-i", str(path),
            "-ac", "1", "-ar", str(ANALYSIS_SR), str(tmp),
        ]
        r = subprocess.run(
            cmd, capture_output=True, text=True,
            creationflags=_no_window(),
        )
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg 변환 실패: {r.stderr[-300:]}")
        return sf.read(str(tmp), dtype="float32")


def _no_window() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


VOCAL_HINTS = ["음성", "보컬", "vocal", "voice"]
TEMPO_HINTS = [
    "드럼", "음악", "반주", "drum", "bgm", "inst",
]


def find_tempo_source(src: str) -> str | None:
    """보컬 스템이면 같은 폴더의 반주 스템 경로 탐지.

    예: NAME_음성.wav → NAME_드럼.wav (존재 시).
    """
    p = Path(src)
    stem = p.stem
    low = stem.lower()
    for v in VOCAL_HINTS:
        idx = low.rfind(v)
        if idx < 0:
            continue
        for h in TEMPO_HINTS:
            cand = p.with_name(
                stem[:idx] + h
                + stem[idx + len(v):] + p.suffix
            )
            if cand.exists():
                log.info("템포용 반주 스템: %s", cand.name)
                return str(cand)
    return None
