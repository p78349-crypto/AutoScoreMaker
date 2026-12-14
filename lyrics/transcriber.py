"""Whisper(faster-whisper) 단어 타임스탬프 추출.

faster-whisper는 지연 임포트: 미설치 환경에서도 앱은 동작.
"""

import json
import logging

from lyrics import config

log = logging.getLogger(__name__)


def transcribe(
    wav: str,
    model_size: str | None = None,
    language: str | None = None,
) -> list[dict]:
    """음원에서 단어 목록 추출.

    반환: [{"text": "사랑", "start": 1.2, "end": 1.6}, ...]
    model_size 미지정 시 로컬 모델 자동 탐지.
    """
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise RuntimeError(
            "faster-whisper 미설치: pip install faster-whisper"
        ) from e

    model_path = model_size or config.resolve_model()
    device, compute = config.resolve_device()
    lang = None if language in (None, "", "auto") else language
    log.info(
        "Whisper 로드: %s (%s %s, lang=%s)",
        model_path, device, compute, lang or "auto",
    )
    model = WhisperModel(
        model_path, device=device, compute_type=compute,
    )
    audio = _load_audio_16k(wav)
    try:
        segments, info = model.transcribe(
            audio, word_timestamps=True, language=lang,
            vad_filter=True, condition_on_previous_text=False,
        )
    except Exception as exc:
        log.warning("VAD 전사 실패, 기본 전사로 재시도: %s", exc)
        segments, info = model.transcribe(
            audio, word_timestamps=True, language=lang,
            condition_on_previous_text=False,
        )
    log.info(
        "언어 감지: %s (%.0f%%)",
        info.language, info.language_probability * 100,
    )
    words: list[dict] = []
    dropped = 0
    for seg in segments:
        if config.should_drop(seg.avg_logprob, seg.text):
            dropped += 1
            continue
        for w in seg.words or []:
            text = w.word.strip()
            if text:
                words.append({
                    "text": text,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                })
    log.info(
        "단어 %d개 추출 (환청 세그먼트 %d개 제외)",
        len(words), dropped,
    )
    return words


def _load_audio_16k(wav: str):
    """soundfile로 모노 16kHz float32 로드 (av 의존 회피)."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly

    data, sr = sf.read(wav, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    if sr != 16000:
        g = np.gcd(int(sr), 16000)
        data = resample_poly(
            data, 16000 // g, int(sr) // g
        ).astype("float32")
    return data


def save_words(words: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {"words": words}, f,
            ensure_ascii=False, indent=1,
        )


def load_words(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("words", [])
