"""오선보 탭 위젯: 음표 보기 + 연주(재생선) + 클릭 선택."""

import logging
import time
import tkinter as tk
from tkinter import ttk

from core.confidence import grade_color
from playback import player
from staffview import render

log = logging.getLogger(__name__)

HELP = (
    "클릭: 선택+음 듣기 | 연주: 선택 위치부터 "
    "(선택 없으면 처음부터)"
)


class StaffPanel(ttk.Frame):
    """읽기 전용 간이 오선보. 피아노롤과 선택 공유."""

    def __init__(self, parent, ctrl):
        super().__init__(parent)
        self.ctrl = ctrl  # PianoRollController (공유)

        bar = ttk.Frame(self, padding=(4, 2))
        bar.pack(fill="x")
        ttk.Button(
            bar, text="▶ 멜로디 연주", width=12,
            command=self._play_melody,
        ).pack(side="left")
        ttk.Button(
            bar, text="▶ 원본 연주", width=11,
            command=self._play_source,
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="■ 정지", width=7,
            command=self._stop,
        ).pack(side="left")
        ttk.Button(
            bar, text="새로고침", width=8,
            command=self.refresh,
        ).pack(side="left", padx=6)
        self._track_lbl = ttk.Label(
            bar, text="", font=("Malgun Gothic", 9, "bold"),
            foreground="#4F9CF9",
        )
        self._track_lbl.pack(side="left", padx=6)
        ttk.Label(
            bar, text=HELP, font=("", 8),
            foreground="#666",
        ).pack(side="left", padx=4)

        self.canvas = tk.Canvas(
            self, bg="white", height=220,
            highlightthickness=0,
        )
        sb = ttk.Scrollbar(
            self, orient="horizontal",
            command=self.canvas.xview,
        )
        self.canvas.configure(xscrollcommand=sb.set)
        sb.pack(side="bottom", fill="x")
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind(
            "<space>",
            lambda e: self.ctrl._play_original(),
        )
        self._hits: list[tuple] = []  # (x, note)
        self._drag_note = None
        self._drag_start = (0.0, 0.0)
        self._drag_orig = (0, 0.0, 0.0)
        self._drag_changed = False
        self._ph = None               # 재생선 아이템
        self._ph_job = None
        self._t0 = 0.0                # 재생 시작(곡 시간)
        self._seek_t0 = 0.0
        self._cur_t = 0.0
        self._dur = 0.0
        self._wall = 0.0

    # ---------- 연주 ----------

    def _start_pos(self) -> float:
        if self.ctrl.sel:
            return min(n.start for n in self.ctrl.sel)
        return self._seek_t0

    def _play_melody(self) -> None:
        notes = self.ctrl.editor.notes
        if not notes:
            return
        t0 = self._start_pos()
        dur = player.play_melody(notes, t0)
        self._playhead_start(t0, dur)

    def _play_source(self) -> None:
        notes = self.ctrl.editor.notes
        if not notes or not self.ctrl.audio_path:
            return
        t0 = self._start_pos()
        end = max(n.end for n in notes)
        player.play_segment(
            self.ctrl.audio_path, t0, end, pad=0.0
        )
        self._playhead_start(t0, end - t0)

    def set_track_name(self, name: str) -> None:
        self._track_lbl.configure(text=f"[{name}]" if name and not name.startswith("[") else name)

    def _stop(self) -> None:
        player.stop()
        if self._ph_job:
            self._seek_t0 = self._cur_t
        self._playhead_stop()
        self._draw_seek_cursor()

    # ---------- 재생선 ----------

    def _draw_seek_cursor(self) -> None:
        self.canvas.delete("seek_cursor")
        if not self.ctrl.editor.notes:
            return
        x = render.PAD_X + self._seek_t0 * render.PPS
        self.canvas.create_line(x, 20, x, 200, fill="#cc0000", width=2, tags="seek_cursor")

    def _playhead_start(self, t0: float, dur: float) -> None:
        self._playhead_stop()
        self.canvas.delete("seek_cursor")
        self._t0, self._dur = t0, dur
        self._cur_t = t0
        self._wall = time.time()
        self._ph = self.canvas.create_line(
            0, 20, 0, 200, fill="#cc0000", width=2,
        )
        self._tick()

    def _playhead_stop(self) -> None:
        if self._ph_job:
            self.after_cancel(self._ph_job)
            self._ph_job = None
        if self._ph:
            self.canvas.delete(self._ph)
            self._ph = None

    def _tick(self) -> None:
        elapsed = time.time() - self._wall
        if elapsed >= self._dur:
            self._playhead_stop()
            self._draw_seek_cursor()
            return
        t = self._t0 + elapsed
        self._cur_t = t
        x = render.PAD_X + t * render.PPS
        self.canvas.coords(self._ph, x, 20, x, 200)
        self._follow(x)
        self._ph_job = self.after(50, self._tick)

    def _follow(self, x: float) -> None:
        """재생선이 화면 밖으로 나가면 따라 스크롤."""
        bbox = self.canvas.bbox("all")
        if not bbox or bbox[2] <= 0:
            return
        w = self.canvas.winfo_width()
        left = self.canvas.canvasx(0)
        if x > left + w - 80 or x < left:
            self.canvas.xview_moveto(
                max(0.0, (x - 100) / bbox[2])
            )

    # ---------- 렌더 ----------

    def refresh(self) -> None:
        c = self.canvas
        self._playhead_stop()
        c.delete("all")
        self._hits = []
        notes = self.ctrl.editor.notes
        if not notes:
            c.create_text(
                200, 100, text="분석 결과가 없습니다",
                fill="#888888",
            )
            return
        bpm = self.ctrl.view.grid_bpm or 120.0
        offset = self.ctrl.view.grid_offset
        t_end = max(n.end for n in notes) + 2.0
        width = int(render.PAD_X + t_end * render.PPS)
        c.configure(scrollregion=(0, 0, width, 240))

        render.draw_staff(c, width)
        render.draw_barlines(c, bpm, offset, t_end)

        sel_ids = {id(n) for n in self.ctrl.sel}
        for n in notes:
            x = render.PAD_X + n.start * render.PPS
            kind = render.glyph_for(n.duration, bpm)
            render.draw_note(
                c, x, n.midi, kind,
                grade_color(n.confidence),
                id(n) in sel_ids,
                n.lyric,
            )
            self._hits.append((x, n))
        self._draw_seek_cursor()

    # ---------- 상호작용 ----------

    def _click(self, event) -> None:
        self.canvas.focus_set()
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        best, dist = None, 14.0
        for x, n in self._hits:
            d = abs(x - cx)
            if d < dist:
                best, dist = n, d
        if best is None:
            self._drag_note = None
            return
        self._drag_note = best
        self._drag_start = (cx, cy)
        self._drag_orig = (best.midi, best.start, best.end)
        self._drag_changed = False
        self.ctrl.sel = [best]
        self.ctrl.refresh()
        self.refresh()
        player.play_tone(
            best.midi,
            max(0.3, min(1.5, best.duration)),
        )

    def _drag(self, event) -> None:
        n = self._drag_note
        if n is None:
            return
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        dx = cx - self._drag_start[0]
        dy = cy - self._drag_start[1]
        orig_midi, orig_s, orig_e = self._drag_orig
        new_midi = max(24, min(96, int(orig_midi - round(dy / 5.0))))
        dt = dx / render.PPS
        dur = max(0.05, orig_e - orig_s)
        new_s = max(0.0, round(orig_s + dt, 3))
        if new_midi != n.midi or abs(new_s - n.start) >= 0.02:
            if not self._drag_changed:
                self.ctrl.editor.snapshot()
                self._drag_changed = True
            names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
            n.midi = new_midi
            n.name = f"{names[new_midi % 12]}{new_midi // 12 - 1}"
            n.start = new_s
            n.end = round(new_s + dur, 3)
            self.refresh()

    def _release(self, _event) -> None:
        if self._drag_note is not None and self._drag_changed:
            n = self._drag_note
            self.ctrl._changed()
            player.play_tone(n.midi, max(0.3, min(1.2, n.duration)))
        self._drag_note = None
        self._drag_changed = False
