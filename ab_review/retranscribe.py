# encoding: utf-8
"""원음 파형(슬라이스 또는 전체)에서 직접 MIDI 음표 재추출."""
from __future__ import annotations

import tempfile
import wave
from pathlib import Path

import numpy as np

from ab_review.waveform_sync import compute_onset_envelope
from core import ai_transcriber, engine_runner, note_refiner
from models.note import Note, midi_to_name


def _write_mono_wav(path: Path, pcm: np.ndarray, sr: int = 16000) -> None:
    arr = (np.clip(pcm, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(arr.tobytes())


def _fallback_extract(pcm: np.ndarray, sr: int = 16000) -> list[Note]:
    """Rust 엔진 부재 시 경량 NumPy 자기상관 기반 단선율 음표 추출."""
    if pcm.size < 1024:
        return []
    hop = 160
    win = 1024
    rms_list: list[float] = []
    f0_list: list[float] = []
    min_lag = max(2, int(sr / 1100.0))
    max_lag = min(win // 2, int(sr / 65.0))
    for pos in range(0, pcm.size - win + 1, hop):
        seg = pcm[pos:pos + win]
        rms = float(np.sqrt(np.mean(seg * seg)))
        rms_list.append(rms)
        if rms < 0.02:
            f0_list.append(0.0)
            continue
        seg_c = seg - np.mean(seg)
        ac = np.correlate(seg_c, seg_c, mode="full")[win - 1:]
        if ac[0] <= 1e-8 or max_lag <= min_lag:
            f0_list.append(0.0)
            continue
        sub = ac[min_lag:max_lag]
        idx = int(np.argmax(sub)) + min_lag
        if ac[idx] / ac[0] < 0.35:
            f0_list.append(0.0)
        else:
            f0_list.append(sr / float(idx))

    notes: list[Note] = []
    cur_midi = -1
    st_idx = 0
    for i, freq in enumerate(f0_list):
        m = int(round(69 + 12 * np.log2(freq / 440.0))) if freq > 0 else -1
        if m != cur_midi:
            if cur_midi >= 0 and (i - st_idx) * (hop / sr) >= 0.06:
                st = round(st_idx * hop / sr, 3)
                en = round(i * hop / sr, 3)
                notes.append(Note(st, en, cur_midi, midi_to_name(cur_midi), 0.7))
            cur_midi = m
            st_idx = i
    if cur_midi >= 0 and (len(f0_list) - st_idx) * (hop / sr) >= 0.06:
        st = round(st_idx * hop / sr, 3)
        en = round(len(f0_list) * hop / sr, 3)
        notes.append(Note(st, en, cur_midi, midi_to_name(cur_midi), 0.7))
    return notes


def _align_to_onset_peaks(
    notes: list[Note],
    pcm: np.ndarray,
    sr: int = 16000,
    search_sec: float = 0.06,
) -> None:
    """추출된 음표 시작점을 원음 Spectral Flux 피크에 미세 정렬."""
    hop = 160
    flux = compute_onset_envelope(pcm, sr=sr, hop=hop)
    if flux.size < 3:
        return
    rad = max(1, int(round(search_sec * sr / hop)))
    for n in notes:
        dur = max(0.04, n.end - n.start)
        center = int(round(n.start * sr / hop))
        lo = max(0, center - rad)
        hi = min(flux.size, center + rad + 1)
        if hi <= lo:
            continue
        sub = flux[lo:hi]
        pk = int(np.argmax(sub))
        if float(sub[pk]) >= 0.15:
            new_st = round((lo + pk) * (hop / float(sr)), 3)
            n.start = max(0.0, new_st)
            n.end = round(n.start + dur, 3)


def retranscribe_pcm(
    pcm: np.ndarray,
    sr: int = 16000,
    offset_sec: float = 0.0,
    *,
    engine_mode: str = "lite",
    source_name: str = "",
) -> list[Note]:
    """원음 PCM 배열에서 직접 음표를 재추출하고 offset_sec만큼 시간 이동."""
    if pcm.size == 0:
        return []
    notes: list[Note] | None = None
    if engine_mode == "ai":
        with tempfile.TemporaryDirectory() as tmp:
            wav_p = Path(tmp) / "seg_ai.wav"
            _write_mono_wav(wav_p, pcm, sr=sr)
            ai_notes, _ = ai_transcriber.transcribe_ai(str(wav_p), source_name or "general")
            if ai_notes is not None:
                notes = note_refiner.refine(ai_notes)
    if notes is None and engine_runner.engine_exists():
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            wav_p = tdir / "seg.wav"
            pitch_p = tdir / "pitch.json"
            notes_p = tdir / "notes.json"
            _write_mono_wav(wav_p, pcm, sr=sr)
            engine_runner.run_f0(str(wav_p), str(pitch_p))
            raw = engine_runner.run_boundary(str(wav_p), str(pitch_p), str(notes_p))
            notes = note_refiner.refine(raw)
    elif notes is None:
        notes = _fallback_extract(pcm, sr=sr)

    _align_to_onset_peaks(notes, pcm, sr=sr)
    if offset_sec != 0.0:
        for n in notes:
            n.start = round(n.start + offset_sec, 3)
            n.end = round(n.end + offset_sec, 3)
    return notes
