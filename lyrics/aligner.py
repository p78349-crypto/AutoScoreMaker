"""가사-음표 정렬: 단어 타임스탬프 → 음표별 음절 배분."""

import logging

from models.note import Note

log = logging.getLogger(__name__)


def align(notes: list[Note], words: list[dict]) -> int:
    """단어를 겹치는 음표들에 음절 단위로 배분.

    note.lyric 을 제자리 수정. 반환: 가사가 붙은 음표 수.
    """
    for n in notes:
        n.lyric = ""
    count = 0
    for w in words:
        targets = _overlapping(notes, w["start"], w["end"])
        if not targets:
            near = _nearest(notes, w["start"])
            targets = [near] if near else []
        count += _distribute(targets, w["text"])
    log.info(
        "정렬: 단어 %d개 → 음표 %d개에 가사 부여",
        len(words), count,
    )
    return count


def _overlapping(
    notes: list[Note], start: float, end: float
) -> list[Note]:
    return [
        n for n in notes
        if n.start < end and n.end > start
    ]


def _nearest(
    notes: list[Note], t: float, tol: float = 0.3
) -> Note | None:
    best, dist = None, tol
    for n in notes:
        d = abs(n.start - t)
        if d < dist:
            best, dist = n, d
    return best


def _distribute(targets: list[Note], text: str) -> int:
    """음절(문자) 단위로 순서대로 배분. 남으면 마지막에 합침."""
    if not targets:
        return 0
    syls = [ch for ch in text if not ch.isspace()]
    if not syls:
        return 0
    added = 0
    for i, n in enumerate(targets):
        if i >= len(syls):
            break
        if i == len(targets) - 1:
            chunk = "".join(syls[i:])  # 남은 음절 합침
        else:
            chunk = syls[i]
        n.lyric = (n.lyric + chunk) if n.lyric else chunk
        added += 1
    return added
