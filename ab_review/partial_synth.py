# encoding: utf-8
"""Dirty Region Caching 기반 부분 신스 렌더러."""
from __future__ import annotations

from typing import Any

import numpy as np

PRESET_ENVELOPE = {
    "piano": (0.008, 0.14),
    "guitar": (0.010, 0.16),
    "drums": (0.004, 0.08),
    "strings": (0.060, 0.20),
    "general": (0.015, 0.12),
}


def _synth_note_wave(
    midi: int,
    dur_sec: float,
    sr: int,
    preset: str = "general",
) -> np.ndarray:
    """단일 음표의 경량 신스 파형 생성 (배음 + ADSR)."""
    n_samples = max(1, int(round(dur_sec * sr)))
    t = np.arange(n_samples, dtype=np.float32) / float(sr)
    freq = 440.0 * (2.0 ** ((midi - 69) / 12.0))
    wave = (
        0.65 * np.sin(2.0 * np.pi * freq * t)
        + 0.25 * np.sin(4.0 * np.pi * freq * t)
        + 0.10 * np.sin(6.0 * np.pi * freq * t)
    )
    atk_s, rel_s = PRESET_ENVELOPE.get(preset, PRESET_ENVELOPE["general"])
    atk_n = min(n_samples, max(1, int(atk_s * sr)))
    rel_n = min(n_samples, max(1, int(rel_s * sr)))
    env = np.ones(n_samples, dtype=np.float32)
    env[:atk_n] = np.linspace(0.0, 1.0, atk_n, dtype=np.float32)
    env[-rel_n:] *= np.linspace(1.0, 0.0, rel_n, dtype=np.float32)
    return (wave * env * 0.35).astype(np.float32)


class PartialSynthEngine:
    """수정된 음표 주변(Dirty Region)만 재합성하는 신스 버퍼 엔진."""

    def __init__(
        self,
        total_sec: float,
        sr: int = 16000,
        preset: str = "general",
        release_tail_sec: float = 0.20,
    ) -> None:
        self.sr = sr
        self.preset = preset
        self.release_tail_sec = release_tail_sec
        self.buffer = np.zeros(max(1, int(round(total_sec * sr))), np.float32)
        self.last_dirty_range: tuple[float, float] = (0.0, 0.0)

    def render_all(self, notes: list[Any]) -> np.ndarray:
        """전체 음표 초기 렌더링."""
        self.buffer.fill(0.0)
        self.update_region(notes, 0.0, len(self.buffer) / float(self.sr))
        return self.buffer

    def update_region(
        self,
        notes: list[Any],
        dirty_start: float,
        dirty_end: float,
    ) -> tuple[float, float]:
        """수정된 음표의 [start-tail, end+tail] 구간만 부분 재합성."""
        t0 = max(0.0, dirty_start - self.release_tail_sec)
        t1 = min(
            len(self.buffer) / float(self.sr),
            dirty_end + self.release_tail_sec,
        )
        i0 = int(round(t0 * self.sr))
        i1 = int(round(t1 * self.sr))
        if i1 <= i0:
            return (t0, t1)

        region = np.zeros(i1 - i0, dtype=np.float32)
        for n in notes:
            if n.end < t0 or n.start > t1:
                continue
            w = _synth_note_wave(n.midi, max(0.03, n.end - n.start),
                                 self.sr, self.preset)
            ns = int(round(n.start * self.sr))
            ne = ns + w.size
            ov_s = max(i0, ns)
            ov_e = min(i1, ne)
            if ov_e > ov_s:
                region[ov_s - i0:ov_e - i0] += w[ov_s - ns:ov_e - ns]

        self.buffer[i0:i1] = np.clip(region, -0.98, 0.98)
        self.last_dirty_range = (round(t0, 3), round(t1, 3))
        return self.last_dirty_range
