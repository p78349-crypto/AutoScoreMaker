"""자동 보정: 초보자를 위한 원클릭 음표 수리.

순수 로직 (UI 비의존). 원본 리스트는 변경하지 않는다.
"""

import logging
from dataclasses import replace

from models.note import Note, midi_to_name

log = logging.getLogger(__name__)

LOW_CONF = 0.35        # 이 미만이면 잡음으로 간주
OCTAVE_GAP = 10        # 이웃과 10반음 이상 차이 = 옥타브 튐
NEAR = 4               # ±12 이동 후 이웃과 4반음 이내면 채택


def auto_fix(notes: list[Note]) -> tuple[list[Note], str]:
    """(보정된 새 목록, 요약문) 반환."""
    out = [replace(n) for n in notes]
    dropped = _drop_noise(out)
    out = [n for n in out if n.confidence >= 0]
    fixed = _fix_octaves(out)
    report = (
        f"잡음 제거 {dropped}개, 옥타브 보정 {fixed}개"
    )
    log.info("자동 보정: %s", report)
    return out, report


def _drop_noise(notes: list[Note]) -> int:
    """저신뢰(<0.35) 음표 표시 후 제거."""
    count = 0
    for n in notes:
        if n.confidence < LOW_CONF:
            n.confidence = -1.0
            count += 1
    notes[:] = [n for n in notes if n.confidence >= 0]
    return count


def _fix_octaves(notes: list[Note]) -> int:
    """이웃 대비 옥타브 단위로 튄 음표를 접어 넣기.

    중앙값은 수정 전 스냅샷에서 구한다 (연쇄 오염 방지).
    이웃이 3개 미만이면 판단 보류.
    """
    orig = [n.midi for n in notes]
    count = 0
    for i, n in enumerate(notes):
        med = _neighbor_median(orig, i)
        if med is None:
            continue
        diff = orig[i] - med
        if abs(diff) < OCTAVE_GAP:
            continue
        shift = -12 if diff > 0 else 12
        cand = orig[i] + shift
        while abs(cand - med) >= OCTAVE_GAP:
            cand += shift
        if abs(cand - med) <= NEAR and 0 <= cand <= 127:
            n.midi = cand
            n.name = midi_to_name(cand)
            count += 1
    return count


def _neighbor_median(
    midis: list[int], i: int, k: int = 2
) -> int | None:
    vals = [
        midis[j]
        for j in range(
            max(0, i - k), min(len(midis), i + k + 1)
        )
        if j != i
    ]
    if len(vals) < 3:
        return None
    vals.sort()
    return vals[len(vals) // 2]
