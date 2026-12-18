# encoding: utf-8
"""winsound 호환 5~10ms 크로스페이드 A/B 믹서 및 루프 제어."""
from __future__ import annotations

import tempfile
import wave
from pathlib import Path

import numpy as np

try:
    import winsound
except ImportError:  # pragma: no cover
    winsound = None

_ALT_IDX = 0


def apply_fade(
    pcm: np.ndarray, sr: int = 16000, fade_ms: float = 8.0
) -> np.ndarray:
    """양 끝단에 5~10ms 페이드인/아웃을 적용해 팝 노이즈 방지."""
    out = pcm.astype(np.float32).copy()
    n_fade = min(out.size // 2, max(1, int(sr * fade_ms / 1000.0)))
    if n_fade > 0 and out.size >= 2 * n_fade:
        ramp = np.linspace(0.0, 1.0, n_fade, dtype=np.float32)
        out[:n_fade] *= ramp
        out[-n_fade:] *= ramp[::-1]
    return out


def build_ab_loop_buffer(
    orig_slice: np.ndarray,
    synth_slice: np.ndarray,
    sr: int = 16000,
    gap_sec: float = 0.3,
) -> np.ndarray:
    """원음 -> 무음 0.3s -> MIDI 신스 연속 A/B 비교 버퍼 생성."""
    a = apply_fade(orig_slice, sr=sr, fade_ms=8.0)
    b = apply_fade(synth_slice, sr=sr, fade_ms=8.0)
    gap = np.zeros(max(1, int(sr * gap_sec)), dtype=np.float32)
    return np.concatenate([a, gap, b, gap])


def play_pcm_async(pcm: np.ndarray, sr: int = 16000) -> Path | None:
    """교대 임시 WAV를 통해 winsound 비동기 재생."""
    global _ALT_IDX
    if winsound is None or pcm.size == 0:
        return None
    _ALT_IDX = 1 - _ALT_IDX
    tmp = Path(tempfile.gettempdir()) / f"asm_ab_{_ALT_IDX}.wav"
    arr = (np.clip(pcm, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(arr.tobytes())
    flags = winsound.SND_FILENAME | winsound.SND_ASYNC
    winsound.PlaySound(str(tmp), flags)
    return tmp


def stop_audio() -> None:
    """현재 재생 중인 winsound 즉시 정지."""
    if winsound is not None:
        winsound.PlaySound(None, 0)
