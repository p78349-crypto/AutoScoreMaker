# encoding: utf-8
"""이중 파형(원음 vs 생성 MIDI) + 음표 블록 캔버스 렌더러."""
from __future__ import annotations

from typing import Any

import numpy as np

from ab_review.waveform_sync import extract_peak_envelope


def draw_dual_waveform(
    canvas: object,
    orig_slice: np.ndarray,
    synth_slice: np.ndarray,
    notes: list[Any],
    t0: float,
    t1: float,
    selected_note: Any | None,
    overlay: bool = False,
    mask_ranges: list[tuple[float, float]] | None = None,
    zoom: float = 1.0,
) -> int:
    """원음/MIDI 파형과 음표 블록을 동일 시간축에 렌더링하고 전체 폭 반환."""
    canvas.delete("all")
    cw = max(canvas.winfo_width(), 400)
    h = max(canvas.winfo_height(), 220)
    dur = max(t1 - t0, 0.01)
    w = cw if zoom <= 1.01 else max(cw, int(round(cw * zoom)))
    canvas.configure(scrollregion=(0, 0, w, h))

    if mask_ranges:
        for ms, me in mask_ranges:
            if me <= t0 or ms >= t1:
                continue
            x0 = max(0.0, (ms - t0) / dur * w)
            x1 = min(float(w), (me - t0) / dur * w)
            canvas.create_rectangle(
                x0, 0, x1, h, fill="#2B2D38", outline=""
            )

    pts = min(480, max(120, w // 4))
    env_a = extract_peak_envelope(orig_slice, pts)
    env_b = extract_peak_envelope(synth_slice, pts)

    if overlay:
        _draw_wave_band(canvas, env_a, w, h * 0.40, h * 0.35, "#38BDF8")
        _draw_wave_band(canvas, env_b, w, h * 0.40, h * 0.35, "#F59E0B")
    else:
        _draw_wave_band(canvas, env_a, w, h * 0.22, h * 0.18, "#38BDF8")
        _draw_wave_band(canvas, env_b, w, h * 0.56, h * 0.18, "#F59E0B")
        canvas.create_text(
            10, 12, text="원음 파형", anchor="w", fill="#38BDF8",
            font=("Malgun Gothic", 9, "bold"),
        )
        canvas.create_text(
            10, h * 0.40, text="생성(MIDI) 파형", anchor="w",
            fill="#F59E0B", font=("Malgun Gothic", 9, "bold"),
        )

    bar_y1, bar_y2 = h * 0.78, h - 8
    canvas.create_line(0, bar_y1 - 4, w, bar_y1 - 4, fill="#3B4252")
    for n in notes:
        if n.end <= t0 or n.start >= t1:
            continue
        x0 = max(0.0, (n.start - t0) / dur * w)
        x1 = min(float(w), (n.end - t0) / dur * w)
        is_sel = n is selected_note
        fill = "#10B981" if is_sel else "#4F9CF9"
        outline = "#FFFFFF" if is_sel else "#1E293B"
        canvas.create_rectangle(
            x0, bar_y1, max(x1, x0 + 4), bar_y2,
            fill=fill, outline=outline, width=1.5 if is_sel else 1.0,
        )
    return w


def _draw_wave_band(
    canvas: object,
    env: np.ndarray,
    w: int,
    mid_y: float,
    amp_h: float,
    color: str,
) -> None:
    if env.size == 0:
        return
    step_x = w / float(env.size)
    mx = max(float(env.max()), 1e-4)
    for idx, val in enumerate(env):
        x = idx * step_x
        dy = (float(val) / mx) * amp_h
        canvas.create_line(x, mid_y - dy, x, mid_y + dy, fill=color)
