"""기타(6선)·베이스(4선) 표준 튜닝 기반 TAB(줄·프렛) 운지 계산."""
from __future__ import annotations

GUITAR_TUNING: tuple[int, ...] = (64, 59, 55, 50, 45, 40)  # 1번줄(E4)~6번줄(E2)
BASS_TUNING: tuple[int, ...] = (43, 38, 33, 28)           # 1번줄(G2)~4번줄(E1)
_PITCH_STEPS = ("C", "C", "D", "D", "E", "F", "F", "G", "G", "A", "A", "B")
_PITCH_ALTERS = (0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0)


def tuning_for(kind: str) -> tuple[int, ...] | None:
    low = str(kind).lower()
    if "guitar" in low or "기타" in low:
        return GUITAR_TUNING
    if "bass" in low or "베이스" in low:
        return BASS_TUNING
    return None


def midi_to_tuning_xml(midi: int) -> tuple[str, int, int]:
    """MusicXML <staff-tuning>용 (step, alter, octave) 반환."""
    pc = midi % 12
    return _PITCH_STEPS[pc], _PITCH_ALTERS[pc], midi // 12 - 1


def assign_tab(
    midi: int,
    tuning: tuple[int, ...],
    prev_fret: int | None = None,
    max_fret: int = 20,
) -> tuple[int, int]:
    """단일 음표의 (줄 번호 1..N, 프렛 0..max_fret) 계산."""
    lo, hi = min(tuning), max(tuning) + max_fret
    m = int(midi)
    while m < lo:
        m += 12
    while m > hi:
        m -= 12

    anchor = 3 if prev_fret is None else prev_fret
    best: tuple[float, int, int] | None = None
    for idx, open_midi in enumerate(tuning):
        fret = m - open_midi
        if 0 <= fret <= max_fret:
            cost = 1.5 if fret == 0 else abs(fret - anchor) + fret * 0.25
            cand = (cost, idx + 1, fret)
            if best is None or cand < best:
                best = cand
    if best is None:
        return 1, 0
    return best[1], best[2]


def compute_tab_positions(notes: list, kind: str) -> dict[int, tuple[int, int]]:
    """음표 목록에 대해 포지션 이동을 최소화한 {id(note): (string, fret)} 반환."""
    tuning = tuning_for(kind)
    if tuning is None:
        return {}
    out: dict[int, tuple[int, int]] = {}
    prev_fret: int | None = None
    for n in sorted(notes, key=lambda x: x.start):
        s_num, fret = assign_tab(n.midi, tuning, prev_fret)
        out[id(n)] = (s_num, fret)
        if fret > 0:
            prev_fret = fret
    return out
