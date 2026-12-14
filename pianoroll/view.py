"""Piano Roll 캔버스 렌더링 + 좌표 변환 + 히트 테스트."""

import tkinter as tk
from tkinter import ttk

from core.confidence import grade_color
from models.note import Note, midi_to_name
from playback.player import parse_meter

RULER_H = 22
GUTTER_W = 44
PAD = 4
BLACK_KEYS = {1, 3, 6, 8, 10}
RESIZE_PX = 6


class PianoRollView:
    """캔버스 그리기 전담. 상태는 외부(controller)가 소유."""

    def __init__(self, parent: tk.Widget, height: int = 420):
        self.frame = ttk.Frame(parent)
        self.height = height
        self.pps = 120.0           # pixels per second
        self.lo, self.hi = 48, 72  # 표시 MIDI 범위
        self.row_h = 12
        self.grid_bpm = 0.0        # 0이면 격자 미표시
        self.grid_offset = 0.0
        self.grid_meter = "4/4"

        self.gutter = tk.Canvas(
            self.frame, width=GUTTER_W, height=height,
            bg="white", highlightthickness=0,
        )
        self.gutter.pack(side="left", fill="y")
        self.canvas = tk.Canvas(
            self.frame, height=height, bg="white",
            highlightthickness=0,
        )
        sb = ttk.Scrollbar(
            self.frame, orient="horizontal",
            command=self.canvas.xview,
        )
        self.canvas.configure(xscrollcommand=sb.set)
        sb.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

    # ---------- 좌표 변환 ----------

    def set_grid(self, bpm: float, offset: float, meter: str | None = None) -> None:
        """박자 격자 설정 (bpm<=0 이면 숨김)."""
        self.grid_bpm = max(0.0, bpm)
        self.grid_offset = offset
        if meter:
            self.grid_meter = meter

    def fit_range(self, notes: list[Note]) -> None:
        """노트 범위에 맞춰 표시 MIDI 범위·행 높이 조정."""
        if notes:
            midis = [n.midi for n in notes]
            self.lo = max(0, min(midis) - 2)
            self.hi = min(127, max(midis) + 2)
        else:
            self.lo, self.hi = 48, 72
        rows = self.hi - self.lo + 1
        usable = self.height - RULER_H
        self.row_h = max(6, min(16, usable // max(rows, 1)))

    def x(self, t: float) -> float:
        return PAD + t * self.pps

    def time_at(self, cx: float) -> float:
        return max(0.0, (cx - PAD) / self.pps)

    def y(self, midi: int) -> float:
        return RULER_H + (self.hi - midi) * self.row_h

    def midi_at(self, cy: float) -> int:
        m = self.hi - int((cy - RULER_H) // self.row_h)
        return min(127, max(0, m))

    # ---------- 히트 테스트 ----------

    def hit(
        self, cx: float, cy: float, notes: list[Note]
    ) -> tuple[Note | None, str]:
        """(노트, 'move'|'resize'|'') 반환. 캔버스 좌표 기준."""
        for n in reversed(notes):
            x1, x2 = self.x(n.start), self.x(n.end)
            y1 = self.y(n.midi)
            if y1 <= cy < y1 + self.row_h and \
                    x1 - 1 <= cx <= x2 + 1:
                zone = (
                    "resize" if cx >= x2 - RESIZE_PX else "move"
                )
                return n, zone
        return None, ""

    # ---------- 그리기 ----------

    def redraw(
        self, notes: list[Note], sel: list[Note]
    ) -> None:
        c = self.canvas
        c.delete("all")
        t_end = max(
            [n.end for n in notes], default=4.0
        ) + 2.0
        w = int(self.x(t_end))
        h = RULER_H + (self.hi - self.lo + 1) * self.row_h
        c.configure(scrollregion=(0, 0, w, h + 4))

        self._draw_rows(w, h)
        self._draw_beats(t_end, h)
        self._draw_ruler(t_end, h)
        self._draw_gutter(h)

        sel_ids = {id(n) for n in sel}
        for n in notes:
            self._draw_note(n, id(n) in sel_ids)

    def _draw_rows(self, w: int, h: int) -> None:
        c = self.canvas
        for m in range(self.lo, self.hi + 1):
            yy = self.y(m)
            if m % 12 in BLACK_KEYS:
                c.create_rectangle(
                    0, yy, w, yy + self.row_h,
                    fill="#f2f2f2", outline="",
                )
            c.create_line(
                0, yy, w, yy, fill="#e0e0e0",
            )

    def _draw_beats(self, t_end: float, h: int) -> None:
        """비트 세로선 (박자표 기준 마디선 굵게)."""
        if self.grid_bpm <= 0:
            return
        c = self.canvas
        try:
            num, denom = parse_meter(self.grid_meter)
        except ValueError:
            num, denom = 4, 4
        beat = (60.0 / self.grid_bpm) * (4.0 / denom)
        t = self.grid_offset
        k = 0
        while t <= t_end:
            bar = k % num == 0
            c.create_line(
                self.x(t), RULER_H, self.x(t), h,
                fill="#8aa8c8" if bar else "#c8d8e8",
                width=2 if bar else 1,
            )
            t += beat
            k += 1

    def _draw_ruler(self, t_end: float, h: int) -> None:
        c = self.canvas
        step = 1.0 if self.pps < 150 else 0.5
        t = 0.0
        while t <= t_end:
            xx = self.x(t)
            c.create_line(xx, 0, xx, h, fill="#d5d5d5")
            c.create_text(
                xx + 2, 4, anchor="nw",
                text=f"{t:g}s", font=("", 8),
                fill="#666666",
            )
            t += step

    def _draw_gutter(self, h: int) -> None:
        g = self.gutter
        g.delete("all")
        for m in range(self.lo, self.hi + 1):
            yy = self.y(m)
            if m % 12 == 0:  # C 음만 라벨
                g.create_text(
                    GUTTER_W - 4, yy + self.row_h / 2,
                    anchor="e", text=midi_to_name(m),
                    font=("", 8), fill="#444444",
                )
                g.create_line(
                    0, yy, GUTTER_W, yy, fill="#cccccc",
                )

    def _draw_note(self, n: Note, selected: bool) -> None:
        x1, x2 = self.x(n.start), self.x(n.end)
        y1 = self.y(n.midi)
        self.canvas.create_rectangle(
            x1, y1 + 1, x2, y1 + self.row_h - 1,
            fill=grade_color(n.confidence),
            outline="#003366" if selected else "#555555",
            width=2 if selected else 1,
        )
        if n.lyric:
            self.canvas.create_text(
                x1 + 2, y1 + self.row_h + 1,
                anchor="nw", text=n.lyric,
                font=("", 8), fill="#333333",
            )
