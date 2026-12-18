# encoding: utf-8
"""Spectral Flux Onset 정규화 및 교차 상관 기반 파형 동기화 지표."""
from __future__ import annotations

import numpy as np


def extract_peak_envelope(
    pcm: np.ndarray,
    points: int = 240,
) -> np.ndarray:
    """캔버스 시각화용 다운샘플 Peak 엔벨로프 추출."""
    if pcm.size == 0 or points <= 0:
        return np.zeros(max(points, 1), dtype=np.float32)
    step = max(1, pcm.size // points)
    usable = (pcm.size // step) * step
    blocks = np.abs(pcm[:usable]).reshape(-1, step)
    peaks = blocks.max(axis=1).astype(np.float32)
    if peaks.size < points:
        peaks = np.pad(peaks, (0, points - peaks.size))
    return peaks[:points]


def compute_onset_envelope(
    pcm: np.ndarray,
    sr: int = 16000,
    hop: int = 160,
    win: int = 512,
) -> np.ndarray:
    """Spectral Flux 기반 0~1 정규화 Onset Envelope 추출."""
    if pcm.size < win:
        return np.zeros(1, dtype=np.float32)
    hann = np.hanning(win).astype(np.float32)
    frames = []
    for pos in range(0, pcm.size - win + 1, hop):
        spec = np.abs(np.fft.rfft(pcm[pos:pos + win] * hann))
        frames.append(spec)
    if len(frames) < 2:
        return np.zeros(1, dtype=np.float32)

    mags = np.vstack(frames)
    diff = np.maximum(0.0, mags[1:] - mags[:-1])
    flux = diff.sum(axis=1).astype(np.float32)
    mx = float(flux.max())
    if mx > 1e-8:
        flux /= mx
    return flux


def compute_sync_metrics(
    orig_pcm: np.ndarray,
    synth_pcm: np.ndarray,
    sr: int = 16000,
    hop: int = 160,
    onset_weight: float = 0.65,
) -> tuple[float, float]:
    """교차 상관 기반 (타이밍 오차 ms, 파형 유사도 %) 계산."""
    e_orig = compute_onset_envelope(orig_pcm, sr=sr, hop=hop)
    e_syn = compute_onset_envelope(synth_pcm, sr=sr, hop=hop)
    n = min(e_orig.size, e_syn.size)
    if n < 4:
        return 0.0, 0.0
    a = e_orig[:n]
    b = e_syn[:n]

    max_lag = min(25, n // 3)
    best_lag = 0
    best_corr = -1.0
    norm_a = float(np.linalg.norm(a))
    norm_b = float(np.linalg.norm(b))
    denom = max(norm_a * norm_b, 1e-8)

    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            c = float(np.dot(a[lag:], b[:n - lag])) / denom
        else:
            c = float(np.dot(a[:n + lag], b[-lag:])) / denom
        if c > best_corr:
            best_corr = c
            best_lag = lag

    zero_corr = float(np.dot(a, b)) / denom
    p_orig = extract_peak_envelope(orig_pcm, 64)
    p_syn = extract_peak_envelope(synth_pcm, 64)
    p_den = max(
        float(np.linalg.norm(p_orig)) * float(np.linalg.norm(p_syn)), 1e-8
    )
    sustain_corr = float(np.dot(p_orig, p_syn)) / p_den
    score = onset_weight * zero_corr + (1.0 - onset_weight) * sustain_corr
    offset_ms = round(best_lag * (hop / float(sr)) * 1000.0, 1)
    similarity = round(max(0.0, min(100.0, score * 100.0)), 1)
    return offset_ms, similarity
