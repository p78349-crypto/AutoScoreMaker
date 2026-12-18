"""악기별 정밀 AI 채보 라우터 및 멀티 GPU 디바이스 배정.

모델이나 CUDA가 없는 저사양 환경에서는 None을 반환해
기존 Rust(asm_engine.exe) 파이프라인으로 안전하게 폴백한다.
"""
from __future__ import annotations

import importlib
import logging
import sys
from pathlib import Path
from typing import Any

from models.note import Note, midi_to_name

log = logging.getLogger(__name__)

_ROOT = Path(__file__).resolve().parent.parent
_MODEL_DIRS = (_ROOT / "models", Path(r"D:\AIModel"))

_PIANO_KEYS = ("피아노", "piano", "keys", "keyboard", "ep", "synth")
_GUITAR_KEYS = ("기타", "guitar", "elec", "acoustic", "음악", "other")
_VOCAL_KEYS = ("음성", "보컬", "vocal", "voice", "sing", "melody")
_BASS_KEYS = ("베이스", "bass")
_DRUM_KEYS = ("드럼", "drum", "perc")


def detect_instrument(source_name: str) -> str:
    """파일명/경로에서 악기 종류 추론."""
    low = Path(source_name).stem.lower()
    if any(k in low for k in _DRUM_KEYS):
        return "drum"
    if any(k in low for k in _BASS_KEYS):
        return "bass"
    if any(k in low for k in _VOCAL_KEYS):
        return "vocal"
    if any(k in low for k in _PIANO_KEYS):
        return "piano"
    if any(k in low for k in _GUITAR_KEYS):
        return "guitar"
    return "general"


def available_gpus() -> list[str]:
    """사용 가능한 CUDA GPU 디바이스 목록 반환."""
    try:
        import torch

        if torch.cuda.is_available():
            cnt = int(torch.cuda.device_count())
            return [f"cuda:{i}" for i in range(cnt)]
    except Exception:
        pass
    return []


def pick_device(track_index: int = 0) -> str:
    """트랙 인덱스를 기준으로 멀티 GPU(예: 5060 x3) 라운드 로빈 배정."""
    gpus = available_gpus()
    if not gpus:
        return "cpu"
    return gpus[track_index % len(gpus)]


def _find_first(candidates: tuple[str, ...]) -> Path | None:
    for base in _MODEL_DIRS:
        if not base.is_dir():
            continue
        for rel in candidates:
            p = base / rel
            if p.exists():
                return p
    return None


def find_model_paths() -> dict[str, Path | None]:
    """로컬/외부 모델 폴더에서 악기별 정밀 모델 경로 탐색."""
    return {
        "piano": _find_first((
            "piano_trans/CRNN_note_F1%3D0.9677_pedal_F1%3D0.9186.pth",
            "piano_trans/CRNN_note_F1=0.9677_pedal_F1=0.9186.pth",
            "bytedance_piano/note_F1=0.9677_pedal_F1=0.9186.pth",
            "piano_transcription/model.pth",
            "piano_transcription.onnx",
        )),
        "basic_pitch": _find_first((
            "basic-pitch-main/basic_pitch/saved_models/icassp_2022/nmp.onnx",
            "basic-pitch-onnx/icassp_2022_nmp.onnx",
            "basic_pitch/nmp.onnx",
            "basic_pitch.onnx",
        )),
        "f0_ai": _find_first((
            "fcpe/fcpe.onnx",
            "rmvpe/rmvpe.onnx",
            "fcpe.onnx",
            "rmvpe.onnx",
        )),
    }


def _ensure_local_pkg_paths() -> None:
    """models/ 내 로컬 패키지 소스 경로를 sys.path에 등록."""
    for sub in (
        "basic-pitch-main",
        "piano_transcription_inference-master",
    ):
        p = _ROOT / "models" / sub
        if p.is_dir() and str(p) not in sys.path:
            sys.path.insert(0, str(p))


def _has_pkg(name: str) -> bool:
    _ensure_local_pkg_paths()
    try:
        importlib.import_module(name)
        return True
    except Exception:
        return False


def get_engine_status() -> dict[str, Any]:
    """현재 GPU 수 및 정밀 AI 모델 준비 상태 요약."""
    gpus = available_gpus()
    paths = find_model_paths()
    has_bp = paths["basic_pitch"] is not None or _has_pkg("basic_pitch")
    has_piano = paths["piano"] is not None or _has_pkg("piano_transcription_inference")
    has_f0 = paths["f0_ai"] is not None
    return {
        "gpus": gpus,
        "gpu_count": len(gpus),
        "models": {
            "piano": has_piano,
            "basic_pitch": has_bp,
            "f0_ai": has_f0,
        },
        "any_ai_ready": has_bp or has_piano or has_f0,
    }


def _run_piano_model(wav_path: str, device: str) -> list[Note] | None:
    if not _has_pkg("piano_transcription_inference"):
        return None
    try:
        import librosa
        from piano_transcription_inference import PianoTranscription

        audio, _ = librosa.load(wav_path, sr=16000, mono=True)
        model_p = find_model_paths()["piano"]
        transcriptor = PianoTranscription(
            device=device,
            checkpoint_path=str(model_p) if model_p else None,
        )
        res = transcriptor.transcribe(audio, None)
        events = res.get("est_note_events", [])
        notes = [
            Note(
                start=round(float(ev["onset_time"]), 3),
                end=round(max(float(ev["offset_time"]), float(ev["onset_time"]) + 0.04), 3),
                midi=int(ev["midi_note"]),
                name=midi_to_name(int(ev["midi_note"])),
                confidence=min(1.0, max(0.5, float(ev.get("velocity", 80)) / 127.0)),
            )
            for ev in events
        ]
        log.info("피아노 정밀 모델 완료 (%s): %d notes", device, len(notes))
        return notes
    except Exception as exc:
        log.warning("피아노 정밀 모델 실행 실패 → 폴백: %s", exc)
        return None


def _run_basic_pitch(wav_path: str) -> list[Note] | None:
    if not _has_pkg("basic_pitch"):
        return None
    try:
        from basic_pitch.inference import predict

        bp_path = find_model_paths()["basic_pitch"]
        if bp_path is not None:
            _, _, note_events = predict(wav_path, model_or_model_path=bp_path)
        else:
            _, _, note_events = predict(wav_path)
        notes = [
            Note(
                start=round(float(st), 3),
                end=round(max(float(en), float(st) + 0.04), 3),
                midi=int(pitch),
                name=midi_to_name(int(pitch)),
                confidence=round(float(amp), 3),
            )
            for st, en, pitch, amp, _ in note_events
        ]
        log.info("Basic Pitch 완료: %d notes", len(notes))
        return notes
    except Exception as exc:
        log.warning("Basic Pitch 실행 실패 → 폴백: %s", exc)
        return None


def transcribe_ai(
    wav_path: str,
    source_name: str,
    track_index: int = 0,
) -> tuple[list[Note] | None, str]:
    """악기별 정밀 AI 모델로 음표 추출. 미설치 시 (None, 사유) 반환."""
    inst = detect_instrument(source_name)
    device = pick_device(track_index)

    if inst == "drum":
        return None, "드럼 트랙은 Rust 어택 엔진 사용"

    if inst == "piano":
        res = _run_piano_model(wav_path, device)
        if res is not None:
            return res, f"피아노 정밀 모델 ({device})"
        res = _run_basic_pitch(wav_path)
        if res is not None:
            return res, f"Basic Pitch ({device})"
        return None, "피아노/Basic Pitch 모델 미설치 — Rust 폴백"

    if inst in ("guitar", "general"):
        res = _run_basic_pitch(wav_path)
        if res is not None:
            return res, f"Basic Pitch ({device})"
        return None, "Basic Pitch 모델 미설치 — Rust 폴백"

    # vocal / bass: FCPE/RMVPE ONNX 또는 Basic Pitch 폴백
    res = _run_basic_pitch(wav_path)
    if res is not None:
        return res, f"Basic Pitch ({device})"
    return None, f"{inst} 정밀 모델 미설치 — Rust 폴백"
