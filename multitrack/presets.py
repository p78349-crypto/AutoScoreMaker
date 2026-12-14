"""스템 분류 + 악기별 분석 프리셋."""

# F0 분석 프리셋 (악기 음역 반영)
PRESETS = {
    "vocal": {"fmin": 65, "fmax": 1047, "frame": 1024},
    "bass": {"fmin": 30, "fmax": 500, "frame": 2048},
    "melodic": {"fmin": 55, "fmax": 1568, "frame": 1024},
}

# GM 프로그램 번호 (멀티트랙 MIDI용)
PROGRAMS = {
    "vocal": 54,     # Voice Oohs
    "bass": 33,      # Fingered Bass
    "melodic": 0,    # Acoustic Piano
}

# 파일명 → 종류. 앞 항목 우선 (기타음은 기타보다 먼저).
SKIP_WORDS = ["기타음", "무음", "음악", "mix", "other"]
STEM_WORDS = [
    ("보컬", "vocal"), ("음성", "vocal"),
    ("vocal", "vocal"), ("voice", "vocal"),
    ("베이스", "bass"), ("bass", "bass"),
    ("드럼", "drum"), ("drum", "drum"),
    ("피아노", "melodic"), ("piano", "melodic"),
    ("기타", "melodic"), ("guitar", "melodic"),
    ("신스", "melodic"), ("synth", "melodic"),
]


def classify(filename: str) -> str | None:
    """파일명에서 스템 종류 판별. 대상 아니면 None."""
    low = filename.lower()
    for w in SKIP_WORDS:
        if w in low:
            return None
    for word, kind in STEM_WORDS:
        if word in low:
            return kind
    return None


def label(filename: str) -> str:
    """트랙 이름용 짧은 라벨 (확장자 제거 후 꼬리)."""
    stem = filename.rsplit(".", 1)[0]
    tail = stem.split("_")[-1]
    return tail[:20] if tail else stem[:20]
