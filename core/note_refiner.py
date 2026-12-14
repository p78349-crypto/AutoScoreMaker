"""음표 정제: 짧은 음 제거, 인접 동일음 병합."""

import logging

from models.note import Note

log = logging.getLogger(__name__)

MIN_DURATION = 0.08    # 80ms 미만 제거
MERGE_GAP = 0.05       # 50ms 이내 간격의 동일음 병합


def refine(
    notes: list[Note],
    min_duration: float = MIN_DURATION,
    merge_gap: float = MERGE_GAP,
) -> list[Note]:
    """정제된 음표 목록 반환 (원본 불변)."""
    merged = _merge_same(notes, merge_gap)
    cleaned = [n for n in merged if n.duration >= min_duration]
    log.info(
        "정제: %d → 병합 %d → 최종 %d",
        len(notes), len(merged), len(cleaned),
    )
    return cleaned


def _merge_same(
    notes: list[Note], gap: float
) -> list[Note]:
    """인접한 동일 MIDI 음표를 하나로 병합."""
    out: list[Note] = []
    for n in notes:
        if (
            out
            and out[-1].midi == n.midi
            and n.start - out[-1].end <= gap
        ):
            prev = out[-1]
            d_prev = prev.duration
            d_cur = n.duration
            total = d_prev + d_cur
            conf = (
                (prev.confidence * d_prev
                 + n.confidence * d_cur) / total
                if total > 0 else prev.confidence
            )
            out[-1] = Note(
                start=prev.start,
                end=n.end,
                midi=prev.midi,
                name=prev.name,
                confidence=conf,
            )
        else:
            out.append(n)
    return out
