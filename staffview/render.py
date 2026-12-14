"""간이 오선보 렌더링 (높은음자리표, 4/4).

MIDI → 오선 위치 변환과 음표 기호 그리기 담당.
"""

LINE_GAP = 10          # 오선 줄 간격(px)
STAFF_TOP = 60         # 첫 줄(F5) y
PPS = 60.0             # 가로: 초당 픽셀
PAD_X = 56             # 음자리표 영역

from playback.player import parse_meter

# 다이어토닉 계단: C D E F G A B
_STEP = {0: 0, 2: 1, 4: 2, 5: 3, 7: 4, 9: 5, 11: 6}
_SHARP = {1: 0, 3: 1, 6: 3, 8: 4, 10: 5}

BOTTOM_E4 = 4 * 7 + 2  # E4 = 오선 맨아래 줄
_DIATONIC_SEMI = (0, 2, 4, 5, 7, 9, 11)


def y_to_midi(y: float) -> int:
    """오선보 y좌표를 가장 가까운 온음계 MIDI 번호로 역산."""
    bottom_y = STAFF_TOP + 4 * LINE_GAP
    d = round(BOTTOM_E4 + (bottom_y - y) / (LINE_GAP / 2))
    octave, step = divmod(d, 7)
    midi = (octave + 1) * 12 + _DIATONIC_SEMI[step]
    return int(min(96, max(24, midi)))


def diatonic(midi: int) -> tuple[int, bool]:
    """(다이어토닉 인덱스, 샵 여부)."""
    octave = midi // 12 - 1
    pc = midi % 12
    if pc in _STEP:
        return octave * 7 + _STEP[pc], False
    return octave * 7 + _SHARP[pc], True


def note_y(midi: int) -> tuple[float, bool]:
    """(y좌표, 샵 여부). 오선 아래 E4 기준."""
    d, sharp = diatonic(midi)
    bottom_y = STAFF_TOP + 4 * LINE_GAP
    y = bottom_y - (d - BOTTOM_E4) * (LINE_GAP / 2)
    return y, sharp


def glyph_for(duration: float, bpm: float) -> str:
    """박 길이 → 'whole'|'half'|'quarter'|'eighth'."""
    beats = duration / (60.0 / bpm) if bpm > 0 else 1.0
    if beats >= 3.5:
        return "whole"
    if beats >= 1.75:
        return "half"
    if beats >= 0.75:
        return "quarter"
    return "eighth"


def draw_staff(canvas, width: int) -> None:
    """오선 5줄 + 높은음자리표."""
    for i in range(5):
        y = STAFF_TOP + i * LINE_GAP
        canvas.create_line(
            8, y, width, y, fill="#555555",
        )
    canvas.create_text(
        26, STAFF_TOP + 2 * LINE_GAP,
        text="\U0001d11e", font=("Segoe UI Symbol", 34),
        fill="#333333",
    )


def draw_note(
    canvas, x: float, midi: int, kind: str,
    color: str, selected: bool, lyric: str = "",
) -> int:
    """음표 1개 그리기. 캔버스 아이템 id(머리) 반환."""
    y, sharp = note_y(midi)
    _ledger_lines(canvas, x, y)
    rx, ry = 6, 4.5
    fill = "" if kind in ("whole", "half") else color
    outline = "#003366" if selected else color
    head = canvas.create_oval(
        x - rx, y - ry, x + rx, y + ry,
        fill=fill, outline=outline,
        width=2 if selected else 1.6,
    )
    if kind != "whole":
        up = midi < 71  # B4 미만은 기둥 위로
        sx = x + rx if up else x - rx
        sy = y - 30 if up else y + 30
        canvas.create_line(
            sx, y, sx, sy, fill=outline, width=1.6,
        )
        if kind == "eighth":
            fy = 10 if up else -10
            canvas.create_line(
                sx, sy, sx + 7, sy + fy,
                fill=outline, width=1.6,
            )
    if sharp:
        canvas.create_text(
            x - 14, y, text="♯", font=("", 11),
            fill=outline,
        )
    if lyric:
        canvas.create_text(
            x, STAFF_TOP + 4 * LINE_GAP + 26,
            text=lyric, font=("", 9), fill="#333333",
        )
    return head


def _ledger_lines(canvas, x: float, y: float) -> None:
    """오선 밖 덧줄."""
    top = STAFF_TOP
    bottom = STAFF_TOP + 4 * LINE_GAP
    ly = top - LINE_GAP
    while y <= ly + 1:
        canvas.create_line(
            x - 9, ly, x + 9, ly, fill="#555555",
        )
        ly -= LINE_GAP
    ly = bottom + LINE_GAP
    while y >= ly - 1:
        canvas.create_line(
            x - 9, ly, x + 9, ly, fill="#555555",
        )
        ly += LINE_GAP


def draw_barlines(
    canvas, bpm: float, offset: float, t_end: float, meter: str = "4/4",
) -> None:
    """박자표 기준 마디선."""
    if bpm <= 0:
        return
    try:
        num, denom = parse_meter(meter)
    except ValueError:
        num, denom = 4, 4
    bar = num * (60.0 / bpm) * (4.0 / denom)
    t = offset
    top = STAFF_TOP
    bottom = STAFF_TOP + 4 * LINE_GAP
    while t <= t_end:
        x = PAD_X + t * PPS
        canvas.create_line(
            x, top, x, bottom, fill="#aaaaaa",
        )
        t += bar
