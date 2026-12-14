"""가사-음표 정렬: 단어 타임스탬프 → 음표별 음절 배분."""

import logging
import re

from models.note import Note

log = logging.getLogger(__name__)
_VOWELS = set("aeiouyAEIOUY")


def split_syllables(word: str) -> list[str]:
    """단어를 음절 단위로 분리. 영어는 모음 군집 기준, 한글 등은 음절(글자) 기준."""
    w = word.strip()
    if not w:
        return []
    if not re.search(r"[A-Za-z]", w):
        out: list[str] = []
        for ch in w:
            if ch.isspace():
                continue
            if not ch.isalnum() and out:
                out[-1] += ch
            else:
                out.append(ch)
        return out

    # 영어: 모음 군집 기준으로 음절 분리, 어말 묵음 'e'는 앞 음절에 병합
    parts: list[str] = []
    cur = ""
    has_vowel = False
    i = 0
    while i < len(w):
        ch = w[i]
        is_v = ch in _VOWELS
        if is_v:
            has_vowel = True
            cur += ch
        else:
            if has_vowel and i + 1 < len(w) and w[i + 1] in _VOWELS:
                parts.append(cur)
                cur = ch
                has_vowel = False
            else:
                cur += ch
        i += 1
    if cur:
        parts.append(cur)
    if len(parts) >= 2 and re.fullmatch(r"[^aeiouyAEIOUY]*e[^A-Za-z]*", parts[-1]):
        parts[-2] += parts[-1]
        parts.pop()
    return parts or [w]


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
    """음절 단위로 순서대로 배분. 남으면 마지막에 합치고 음표가 남으면 멜리스마(_) 표시."""
    if not targets:
        return 0
    syls = split_syllables(text)
    if not syls:
        return 0
    added = 0
    used = min(len(targets), len(syls))
    for i in range(used):
        n = targets[i]
        if i == len(targets) - 1:
            chunk = "".join(syls[i:])
        else:
            chunk = syls[i]
            if i < len(syls) - 1:
                chunk += "-"
        n.lyric = f"{n.lyric} {chunk}".strip() if n.lyric else chunk
        added += 1
    for n in targets[used:]:
        if not n.lyric:
            n.lyric = "_"
    return added
