"""노트 양자화: 박자 격자에 시작/끝 스냅."""

import logging

from models.note import Note

log = logging.getLogger(__name__)


def quantize(
    notes: list[Note],
    bpm: float,
    offset: float = 0.0,
    division: int = 4,
) -> list[Note]:
    """박자당 division 분할 격자로 스냅한 새 목록 반환.

    division=4 → 16분음표 격자 (4/4 기준).
    """
    if bpm <= 0:
        return list(notes)
    grid = 60.0 / bpm / division
    out: list[Note] = []
    for n in notes:
        start = _snap(n.start, offset, grid)
        end = _snap(n.end, offset, grid)
        if end <= start:
            end = start + grid
        out.append(Note(
            start=max(0.0, start),
            end=end,
            midi=n.midi,
            name=n.name,
            confidence=n.confidence,
        ))
    log.info(
        "양자화: %d notes, grid %.3fs (BPM %.1f, 1/%d)",
        len(out), grid, bpm, division * 4,
    )
    return out


def _snap(t: float, offset: float, grid: float) -> float:
    return offset + round((t - offset) / grid) * grid
