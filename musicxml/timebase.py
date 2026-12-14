"""초 단위 노트 → 박자 격자 요소/마디 변환 (4/4 전용).

MusicXML 생성 전 단계의 순수 로직. XML 비의존.
요소 튜플: (start_div, dur_div, note|None, tie)
tie: "" | "start" | "stop" | "both"
"""

import math

from models.note import Note
from playback.player import parse_meter

DIV = 4                    # 4분음표당 분할 (16분 해상도)
BEATS = 4                  # 4/4
MEASURE_DIV = DIV * BEATS  # 마디당 16
VALID_DURS = (16, 12, 8, 6, 4, 3, 2, 1)


def measure_divisions(meter: str = "4/4") -> tuple[int, int, int]:
    """박자표 문자열로부터 (beats, beat_type, 마디당 division 수) 반환."""
    try:
        num, denom = parse_meter(meter)
    except ValueError:
        num, denom = 4, 4
    m_div = max(1, (DIV * 4 * num) // denom)
    return num, denom, m_div


def to_elements(
    notes: list[Note],
    bpm: float,
    offset: float,
    snap: int = 2,
    max_legato_gap: int = 2,
) -> list[tuple]:
    """노트를 8분음표(snap=2) 중심으로 격자화하고 짧은 쉼표를 앞 음표에 연결."""
    spb = 60.0 / bpm
    step = max(1, int(snap))
    quantized = []
    for n in notes:
        s = max(0, round((n.start - offset) / spb * DIV / step) * step)
        d = max(step, round(n.duration / spb * DIV / step) * step)
        quantized.append((s, d, n))
    quantized.sort(key=lambda e: e[0])

    out: list[tuple] = []
    pos = 0
    for s, d, n in quantized:
        if s < pos:           # 단선율 겹침: 앞 음표 우선
            d -= pos - s
            s = pos
            if d < step:
                continue
        if s > pos:
            gap = s - pos
            if out and out[-1][2] is not None and gap <= max_legato_gap:
                ps, pd, pn, pt = out[-1]
                out[-1] = (ps, pd + gap, pn, pt)
            else:
                out.append((pos, gap, None, ""))
        out.append((s, d, n, ""))
        pos = s + d
    return out


def _decompose_dur(dur: int) -> list[int]:
    parts: list[int] = []
    rem = dur
    while rem > 0:
        for v in VALID_DURS:
            if v <= rem:
                parts.append(v)
                rem -= v
                break
    return parts


def split_measures(
    elements: list[tuple],
    measure_div: int = MEASURE_DIV,
) -> list[list[tuple]]:
    """마디 경계 및 유효 음가로 분할. 걸치는 음표는 tie로 연결."""
    m_div = max(1, int(measure_div))
    total = max(
        (s + d for s, d, _, _ in elements), default=0
    )
    n_measures = max(1, math.ceil(total / m_div))
    measures: list[list[tuple]] = [
        [] for _ in range(n_measures)
    ]

    for s, d, note, _ in elements:
        chunks: list[tuple[int, int, int]] = []
        cur_s, rem = s, d
        while rem > 0:
            mi = cur_s // m_div
            space = (mi + 1) * m_div - cur_s
            take = min(rem, space)
            for sub in _decompose_dur(take):
                chunks.append((mi, cur_s - mi * m_div, sub))
                cur_s += sub
            rem -= take
        for idx, (mi, offset_m, sub) in enumerate(chunks):
            first = idx == 0
            last = idx == len(chunks) - 1
            tie = ""
            if note is not None and len(chunks) > 1:
                if first:
                    tie = "start"
                elif last:
                    tie = "stop"
                else:
                    tie = "both"
            measures[mi].append((offset_m, sub, note, tie))

    _pad_last(measures, m_div)
    return measures


def _pad_last(measures: list[list[tuple]], measure_div: int = MEASURE_DIV) -> None:
    """마지막 마디를 유효한 쉼표 길이로 채움."""
    last = measures[-1]
    used = sum(d for _, d, _, _ in last)
    if used < measure_div:
        pos = used
        for sub in _decompose_dur(measure_div - used):
            last.append((pos, sub, None, ""))
            pos += sub
