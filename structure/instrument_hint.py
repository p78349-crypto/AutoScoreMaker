# encoding: utf-8
"""AudioSet 악기 클래스 기반 주 악기 및 채보 프리셋 추정."""
from __future__ import annotations

from collections import Counter

INSTRUMENT_CLASSES = frozenset({
    "Piano",
    "Electric piano",
    "Acoustic guitar",
    "Electric guitar",
    "Guitar",
    "Bass guitar",
    "Violin, fiddle",
    "Cello",
    "Drum kit",
    "Drum",
    "Snare drum",
    "Saxophone",
    "Trumpet",
    "Flute",
    "Synthesizer",
    "Organ",
})

_PRESET_MAP = {
    "Piano": "piano",
    "Electric piano": "piano",
    "Acoustic guitar": "guitar",
    "Electric guitar": "guitar",
    "Guitar": "guitar",
    "Violin, fiddle": "strings",
    "Cello": "strings",
    "Drum kit": "drums",
    "Drum": "drums",
}


def detect_instruments(
    frame_scores: list[dict[str, float]],
    min_score: float = 0.20,
    top_n: int = 3,
) -> tuple[list[str], str]:
    """프레임 점수 목록에서 상위 악기 및 추천 채보 프리셋 반환."""
    counts: Counter[str] = Counter()
    for scores in frame_scores:
        for label, val in scores.items():
            if label in INSTRUMENT_CLASSES and val >= min_score:
                counts[label] += 1
    if not counts:
        return [], "general"

    top_insts = [lbl for lbl, _ in counts.most_common(top_n)]
    preset = "general"
    for inst in top_insts:
        if inst in _PRESET_MAP:
            preset = _PRESET_MAP[inst]
            break
    return top_insts, preset
