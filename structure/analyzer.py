# encoding: utf-8
"""16kHz Mono WAV 기반 곡 구조 분석기 (YAMNet ONNX)."""
from __future__ import annotations

import csv
import wave
from pathlib import Path
from typing import Callable

import numpy as np

from structure.instrument_hint import detect_instruments
from structure.schema import SongStructure
from structure.section_mapper import build_sections

SAMPLE_RATE = 16000
HOP_SEC = 0.48
WIN_SEC = 0.96

FramePredFn = Callable[
    [np.ndarray, float], list[tuple[float, float, dict[str, float]]]
]


def find_yamnet_dir(explicit: Path | None = None) -> Path:
    """YAMNet ONNX 모델 디렉터리 탐색."""
    if explicit is not None and (explicit / "yamnet.onnx").is_file():
        return explicit
    here = Path(__file__).resolve().parent.parent
    candidates = [
        here / "models" / "yamnet-onnx",
        here.parent / "video translator.gemma4" / "Model" / "yamnet-onnx",
    ]
    for cand in candidates:
        if (cand / "yamnet.onnx").is_file():
            return cand
    raise FileNotFoundError("yamnet.onnx 모델을 찾을 수 없습니다.")


def _load_labels(csv_path: Path) -> list[str]:
    labels: list[str] = []
    with csv_path.open("r", encoding="utf-8") as fp:
        for row in csv.DictReader(fp):
            name = (row.get("display_name") or row.get("label") or "").strip()
            if name:
                labels.append(name)
    return labels


def _make_onnx_predictor(model_dir: Path) -> FramePredFn:
    import onnxruntime as ort

    labels = _load_labels(model_dir / "yamnet_class_map.csv")
    sess = ort.InferenceSession(
        str(model_dir / "yamnet.onnx"),
        providers=["CPUExecutionProvider"],
    )
    in_name = sess.get_inputs()[0].name

    def _predict(
        wav: np.ndarray, offset_sec: float
    ) -> list[tuple[float, float, dict[str, float]]]:
        probs_2d = np.asarray(
            sess.run(None, {in_name: wav.astype(np.float32)})[0],
            dtype=np.float32,
        )
        if probs_2d.ndim == 1:
            probs_2d = probs_2d.reshape(1, -1)
        out: list[tuple[float, float, dict[str, float]]] = []
        for idx in range(probs_2d.shape[0]):
            row = probs_2d[idx]
            top_i = np.argsort(row)[::-1][:10]
            scores = {
                labels[i]: round(float(row[i]), 4)
                for i in top_i
                if i < len(labels) and row[i] >= 0.05
            }
            t0 = round(offset_sec + idx * HOP_SEC, 3)
            out.append((t0, round(t0 + WIN_SEC, 3), scores))
        return out

    return _predict


def analyze_wav_structure(
    wav_16k: Path,
    *,
    out_json: Path | None = None,
    model_dir: Path | None = None,
    predictor_override: FramePredFn | None = None,
    min_section_sec: float = 2.0,
) -> SongStructure:
    """16kHz 모노 WAV를 30초 청크로 스트리밍 분석해 SongStructure 생성."""
    predictor = predictor_override
    if predictor is None:
        predictor = _make_onnx_predictor(find_yamnet_dir(model_dir))

    frames: list[tuple[float, float, dict[str, float]]] = []
    chunk_samples = SAMPLE_RATE * 30
    total_sec = 0.0

    with wave.open(str(wav_16k), "rb") as wf:
        sr = wf.getframerate()
        if sr != SAMPLE_RATE or wf.getnchannels() != 1:
            raise ValueError("16kHz 모노 WAV만 지원합니다.")
        total_sec = wf.getnframes() / float(sr)
        offset = 0.0
        while True:
            raw = wf.readframes(chunk_samples)
            if not raw:
                break
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
            arr /= 32768.0
            if arr.size < int(WIN_SEC * sr):
                arr = np.pad(arr, (0, int(WIN_SEC * sr) - arr.size))
            frames.extend(predictor(arr, offset))
            offset += arr.size / float(sr)

    sections, skip_asr, spoken = build_sections(
        frames, min_section_sec=min_section_sec
    )
    insts, preset = detect_instruments([f[2] for f in frames])
    result = SongStructure(
        duration_sec=total_sec,
        detected_instruments=insts,
        recommended_preset=preset,
        sections=sections,
        skip_asr_ranges=skip_asr,
        spoken_ranges=spoken,
    )
    if out_json is not None:
        result.save_json(out_json)
    return result
