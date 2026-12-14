"""경량 Chromagram 기반 마디별 코드명(Am, C, G, F 등) 자동 추정."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from playback.player import parse_meter

log = logging.getLogger(__name__)

_ROOT_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
_ROOT_XML = (
    ("C", 0), ("C", 1), ("D", 0), ("E", -1), ("E", 0), ("F", 0),
    ("F", 1), ("G", 0), ("A", -1), ("A", 0), ("B", -1), ("B", 0),
)
_TEMPLATES: tuple[tuple[str, tuple[tuple[int, float], ...]], ...] = (
    ("", ((0, 1.2), (4, 1.0), (7, 0.9))),
    ("m", ((0, 1.2), (3, 1.0), (7, 0.9))),
    ("7", ((0, 1.1), (4, 0.9), (7, 0.8), (10, 0.65))),
)


def chord_to_xml_parts(chord: str) -> tuple[str, int, str] | None:
    """코드 문자열('Am', 'Bb7', 'C' 등)을 (root_step, root_alter, kind)로 변환."""
    c = chord.strip()
    if not c:
        return None
    if c.endswith("m"):
        root_str, kind = c[:-1], "minor"
    elif c.endswith("7"):
        root_str, kind = c[:-1], "dominant"
    else:
        root_str, kind = c, "major"
    if root_str not in _ROOT_NAMES:
        return None
    step, alter = _ROOT_XML[_ROOT_NAMES.index(root_str)]
    return step, alter, kind


def _load_mix_16k(wav_paths: list[str]) -> tuple[np.ndarray, int]:
    target_sr = 16000
    arrays: list[np.ndarray] = []
    for p in wav_paths:
        if not p or not Path(p).is_file():
            continue
        try:
            data, sr = sf.read(p, dtype="float32")
        except Exception:
            continue
        if data.ndim > 1:
            data = data.mean(axis=1)
        if int(sr) != target_sr and int(sr) > 0:
            step = max(1, int(round(sr / target_sr)))
            if abs(sr / step - target_sr) < 200:
                data = data[::step]
            else:
                from scipy.signal import resample_poly
                g = np.gcd(int(sr), target_sr)
                data = resample_poly(data, target_sr // g, int(sr) // g).astype("float32")
        if len(data) > 0:
            arrays.append(data)
    if not arrays:
        return np.zeros(0, dtype="float32"), target_sr
    max_len = max(len(a) for a in arrays)
    mix = np.zeros(max_len, dtype="float32")
    for a in arrays:
        mix[: len(a)] += a
    return mix, target_sr


def _measure_chroma(
    seg: np.ndarray, sr: int, freqs: np.ndarray, pcs: np.ndarray, valid: np.ndarray,
) -> np.ndarray:
    chroma = np.zeros(12, dtype="float64")
    if len(seg) < 512:
        return chroma
    win_len = min(4096, len(seg))
    hop = max(512, win_len // 2)
    win = np.hanning(win_len)
    f_slice = freqs[valid]
    pc_slice = pcs[valid]
    for start in range(0, len(seg) - win_len + 1, hop):
        frame = seg[start : start + win_len] * win
        mag = np.abs(np.fft.rfft(frame))
        if len(mag) != len(freqs):
            continue
        np.add.at(chroma, pc_slice, mag[valid])
    norm = float(np.linalg.norm(chroma))
    return chroma / norm if norm > 1e-6 else chroma


def estimate_chords(
    wav_paths: list[str],
    bpm: float = 120.0,
    meter: str = "4/4",
    offset: float = 0.0,
    bass_notes: list | None = None,
) -> list[str]:
    """WAV 파일(들)에서 마디별 코드명 리스트(['Am', 'G', ...]) 추정."""
    mix, sr = _load_mix_16k(wav_paths)
    if len(mix) == 0:
        return []
    try:
        num, denom = parse_meter(meter)
    except ValueError:
        num, denom = 4, 4
    sec_per_m = (60.0 / max(40.0, float(bpm))) * (4.0 / denom) * num
    total_sec = len(mix) / float(sr)
    n_measures = max(1, int(np.ceil(max(0.0, total_sec - offset) / sec_per_m)))

    freqs = np.fft.rfftfreq(4096, d=1.0 / sr)
    valid = (freqs >= 65.0) & (freqs <= 1800.0)
    pcs = np.zeros_like(freqs, dtype="int64")
    pcs[valid] = np.round(12.0 * np.log2(freqs[valid] / 440.0) + 69.0).astype("int64") % 12

    rms_all = float(np.sqrt(np.mean(mix ** 2))) if len(mix) else 0.0
    silence_thr = max(1e-4, rms_all * 0.08)

    chords: list[str] = []
    prev = ""
    for mi in range(n_measures):
        t0 = max(0.0, offset + mi * sec_per_m)
        t1 = min(total_sec, offset + (mi + 1) * sec_per_m)
        i0, i1 = int(t0 * sr), int(t1 * sr)
        seg = mix[i0:i1]
        if len(seg) < 512 or float(np.sqrt(np.mean(seg ** 2))) < silence_thr:
            chords.append("")
            continue
        chroma = _measure_chroma(seg, sr, freqs, pcs, valid)
        if float(np.max(chroma)) <= 1e-6:
            chords.append("")
            continue

        bass_pc: int | None = None
        if bass_notes:
            in_m = [n for n in bass_notes if n.start < t1 and n.end > t0]
            if in_m:
                longest = max(in_m, key=lambda n: min(n.end, t1) - max(n.start, t0))
                bass_pc = int(longest.midi) % 12

        best_chord, best_score = "", -1e9
        for r_idx, r_name in enumerate(_ROOT_NAMES):
            for suffix, intervals in _TEMPLATES:
                vec = np.zeros(12, dtype="float64")
                for iv, w in intervals:
                    vec[(r_idx + iv) % 12] = w
                vec /= float(np.linalg.norm(vec))
                score = float(np.dot(chroma, vec))
                if bass_pc is not None and bass_pc == r_idx:
                    score += 0.25
                cand = f"{r_name}{suffix}"
                if cand == prev:
                    score += 0.08
                if score > best_score:
                    best_score = score
                    best_chord = cand
        chords.append(best_chord)
        prev = best_chord
    return chords


def estimate_chords_for_tracks(
    tracks: list,
    bpm: float = 120.0,
    meter: str = "4/4",
) -> list[str]:
    """합주 트랙 목록(기타·베이스·피아노 등, 드럼 제외)에서 코드명 추정."""
    wavs: list[str] = []
    bass_notes: list = []
    for t in tracks:
        tim = str(getattr(t, "_timbre", t.kind)).lower()
        if tim == "drum" or t.kind == "drum":
            continue
        wav = Path(t.work_dir) / "analysis.wav"
        if wav.is_file():
            wavs.append(str(wav))
        if tim == "bass":
            bass_notes.extend(t.notes)
    if not wavs:
        return []
    return estimate_chords(wavs, bpm=bpm, meter=meter, bass_notes=bass_notes or None)
