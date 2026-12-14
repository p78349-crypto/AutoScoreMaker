"""초 단위 노트 → 박자 격자 요소/마디 변환 (4/4 전용).

MusicXML 생성 전 단계의 순수 로직. XML 비의존.
요소 튜플: (start_div, dur_div, note|None, tie)
tie: "" | "start" | "stop" | "both"
"""

import math

from models.note import Note

DIV = 4                    # 4분음표당 분할 (16분 해상도)
BEATS = 4                  # 4/4
MEASURE_DIV = DIV * BEATS  # 마디당 16


def to_elements(
    notes: list[Note], bpm: float, offset: float
) -> list[tuple]:
    """노트를 격자화하고 쉼표로 틈을 메운 연속 요소열 반환."""
    spb = 60.0 / bpm
    quantized = []
    for n in notes:
        s = max(0, round((n.start - offset) / spb * DIV))
        d = max(1, round(n.duration / spb * DIV))
        quantized.append((s, d, n))
    quantized.sort(key=lambda e: e[0])

    out: list[tuple] = []
    pos = 0
    for s, d, n in quantized:
        if s < pos:           # 단선율 겹침: 앞 음표 우선
            d -= pos - s
            s = pos
            if d < 1:
                continue
        if s > pos:
            out.append((pos, s - pos, None, ""))
        out.append((s, d, n, ""))
        pos = s + d
    return out


def split_measures(
    elements: list[tuple],
) -> list[list[tuple]]:
    """마디 경계로 분할. 걸치는 음표는 tie로 연결."""
    total = max(
        (s + d for s, d, _, _ in elements), default=0
    )
    n_measures = max(1, math.ceil(total / MEASURE_DIV))
    measures: list[list[tuple]] = [
        [] for _ in range(n_measures)
    ]

    for s, d, note, _ in elements:
        first = True
        while d > 0:
            mi = s // MEASURE_DIV
            space = (mi + 1) * MEASURE_DIV - s
            take = min(d, space)
            last = d <= space
            tie = ""
            if note is not None:
                if first and not last:
                    tie = "start"
                elif not first and not last:
                    tie = "both"
                elif not first and last:
                    tie = "stop"
            measures[mi].append(
                (s - mi * MEASURE_DIV, take, note, tie)
            )
            s += take
            d -= take
            first = False

    _pad_last(measures)
    return measures


def _pad_last(measures: list[list[tuple]]) -> None:
    """마지막 마디를 쉼표로 채움."""
    last = measures[-1]
    used = sum(d for _, d, _, _ in last)
    if used < MEASURE_DIV:
        last.append((used, MEASURE_DIV - used, None, ""))
