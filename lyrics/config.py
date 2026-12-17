"""가사 모듈 설정: 로컬 모델 탐지 + 장치 자동 선택."""

import logging
import os
import site
import sys
from pathlib import Path

log = logging.getLogger(__name__)

# 로컬 CTranslate2 모델 후보 (우선순위 순)
_APP_ROOT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
_ENV_MODEL = os.environ.get("ASM_WHISPER_MODEL", "").strip()
LOCAL_MODELS = [
    p for p in (
        _ENV_MODEL,
        str(_APP_ROOT / "models" / "faster-whisper-large-v3"),
        str(_APP_ROOT / "models" / "faster-whisper-large-v3-turbo"),
    ) if p
]
FALLBACK_MODEL = "base"  # 미발견 시 자동 다운로드

# 가사 언어 (None=자동감지)
LANGUAGE: str | None = None

# 환청(hallucination) 필터
LOGPROB_MIN = -1.5      # 평균 로그확률 하한 (쓰레기 전사)
HALLUCINATIONS = [
    "감사합니다", "고맙습니다", "박수", "시청해 주셔서", "시청해주셔서",
    "구독", "좋아요", "다음 영상", "자막", "MBC", "KBS", "SBS",
    "Thank you", "Thanks for watching", "Subscribe",
]
# 주의: no_speech_prob는 가창 구간에서도 0.9+가 나와
# 단독 판정 기준으로 쓰지 않는다 (실측: 정상 소절 0.97)


def is_hallucination(text: str) -> bool:
    """짧은 상투 환청 문구 여부."""
    t = text.strip()
    if len(t) > 15:
        return False
    return any(h in t for h in HALLUCINATIONS)


def is_repetitive(text: str) -> bool:
    """동일 단어 반복 쓰레기 ('나라 나라 나라...') 여부."""
    tokens = text.split()
    return len(tokens) >= 6 and len(set(tokens)) <= 2


def should_drop(logprob: float, text: str) -> bool:
    """세그먼트 폐기 여부 종합 판정."""
    return (
        logprob < LOGPROB_MIN
        or is_hallucination(text)
        or is_repetitive(text)
    )


def resolve_model() -> str:
    """존재하는 로컬 모델 경로 또는 폴백 모델명."""
    for p in LOCAL_MODELS:
        if Path(p).exists():
            log.info("로컬 Whisper 모델: %s", p)
            return p
    log.info("로컬 모델 없음 → %s", FALLBACK_MODEL)
    return FALLBACK_MODEL


def _register_cuda_dlls() -> None:
    """pip nvidia-* 패키지의 CUDA DLL 경로 등록."""
    dirs = list(site.getsitepackages())
    dirs.append(site.getusersitepackages())
    for d in dirs:
        bin_dir = Path(d) / "nvidia" / "cublas" / "bin"
        if bin_dir.exists():
            os.add_dll_directory(str(bin_dir))
            os.environ["PATH"] = (
                str(bin_dir) + os.pathsep
                + os.environ.get("PATH", "")
            )
            log.info("CUDA DLL 등록: %s", bin_dir)
            return


def resolve_device() -> tuple[str, str]:
    """(device, compute_type): CUDA 가능 시 GPU float16."""
    try:
        _register_cuda_dlls()
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"
