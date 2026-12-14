"""오선보 탭 위젯: 음표 보기 + 연주(재생선) + 클릭 선택."""

import logging
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

from core.confidence import grade_color
from playback import player
from staffview import render

log = logging.getLogger(__name__)

HELP = (
    "클릭: 선택+음 듣기 | ←→: 1/16 이동 | ↑↓: 반음 | Del: 삭제 | F6: 멜로디 | F7: 원본 | Space: 선택원본"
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
        self.meter_var = tk.StringVar(value=self.ctrl.view.grid_meter)
        self.meter_combo = ttk.Combobox(
            bar, textvariable=self.meter_var,
            values=["4/4", "3/4", "6/8", "2/4", "5/4", "7/8", "9/8", "12/8"],
            state="normal", width=5,
        )
        self.meter_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_meter_changed())
        self.meter_combo.bind("<Return>", lambda _e: self._on_meter_changed())
        self.meter_combo.bind("<FocusOut>", lambda _e: self._on_meter_changed())
        self.meter_combo.pack(side="left", padx=(2, 2))
        ttk.Label(bar, text="BPM").pack(side="left", padx=(2, 2))
        self.bpm_var = tk.IntVar(value=int(round(self.ctrl.view.grid_bpm or 120.0)))
        self.bpm_spin = ttk.Spinbox(
            bar, from_=40, to=240, increment=1, width=4,
            textvariable=self.bpm_var, command=self._on_bpm_changed,
        )
        self.bpm_spin.bind("<Return>", lambda _e: self._on_bpm_changed())
        self.bpm_spin.bind("<FocusOut>", lambda _e: self._on_bpm_changed())
        self.bpm_spin.pack(side="left", padx=(0, 2))
        self._metro_var = tk.BooleanVar(value=False)
        self.chk_metro = ttk.Checkbutton(
            bar, text="박자음", variable=self._metro_var,
            command=self._on_metronome_toggled,
        )
        self.chk_metro.pack(side="left", padx=(2, 2))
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
        self.canvas.bind("<Double-Button-1>", self._double_click)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind(
            "<space>",
            lambda e: self.ctrl._play_original(),
        )
        self.canvas.bind("<Left>", lambda e: self.ctrl._move_x(-1))
        self.canvas.bind("<Right>", lambda e: self.ctrl._move_x(1))
        self.canvas.bind("<Up>", lambda e: self.ctrl._semi(1))
        self.canvas.bind("<Down>", lambda e: self.ctrl._semi(-1))
        self.canvas.bind("<Control-Up>", lambda e: self.ctrl._semi(12))
        self.canvas.bind("<Control-Down>", lambda e: self.ctrl._semi(-12))
        self.canvas.bind("<Delete>", self.ctrl._delete)
        self.canvas.bind("<Control-z>", self.ctrl._undo)
        self.canvas.bind("<Control-d>", self.ctrl._duplicate)
        self.canvas.bind("<Return>", self.ctrl._play_tone)
        self.canvas.bind("<Escape>", lambda e: self._stop())
        self.canvas.bind("<KeyPress-F6>", lambda e: self._shortcut_play("melody", e))
        self.canvas.bind("<KeyRelease-F6>", lambda e: self._shortcut_release("F6"))
        self.canvas.bind("<KeyPress-F7>", lambda e: self._shortcut_play("source", e))
        self.canvas.bind("<KeyRelease-F7>", lambda e: self._shortcut_release("F7"))
        self.canvas.bind("<FocusOut>", self._reset_shortcuts)
        root = self.winfo_toplevel()
        root.bind("<KeyPress-F6>", lambda e: self._root_shortcut_play("melody", e), add="+")
        root.bind("<KeyRelease-F6>", lambda e: self._root_shortcut_release("F6"), add="+")
        root.bind("<KeyPress-F7>", lambda e: self._root_shortcut_play("source", e), add="+")
        root.bind("<KeyRelease-F7>", lambda e: self._root_shortcut_release("F7"), add="+")
        root.bind("<FocusOut>", self._root_reset_shortcuts, add="+")
        self._hits: list[tuple] = []  # (x, note)
        self._drag_note = None
        self._drag_start = (0.0, 0.0)
        self._drag_orig = (0, 0.0, 0.0)
        self._drag_changed = False
        self._ph = None               # 재생선 아이템
        self._ph_job = None
        self._play_mode: str | None = None
        self._keys_down: set[str] = set()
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

    def _root_shortcut_play(self, mode: str, event):
        if not self.winfo_exists():
            return None
        widget = getattr(event, "widget", None)
        if widget is None or widget.winfo_toplevel() is not self.winfo_toplevel():
            return None
        return self._shortcut_play(mode, event)

    def _root_shortcut_release(self, key: str) -> None:
        if self.winfo_exists():
            self._shortcut_release(key)

    def _root_reset_shortcuts(self, _event=None) -> None:
        if self.winfo_exists():
            self._reset_shortcuts()

    def _shortcut_play(self, mode: str, event):
        alt_mask = 0x20000 if sys.platform == "win32" else 0x0008
        if event.state & (0x0001 | 0x0004 | alt_mask) or not self.canvas.winfo_ismapped():
            return None
        key = "F6" if mode == "melody" else "F7"
        if key not in self._keys_down:
            self._keys_down.add(key)
            if self._play_mode == mode:
                self._stop()
            elif mode == "melody":
                self._play_melody()
            else:
                self._play_source()
        return "break"

    def _shortcut_release(self, key: str) -> None:
        self._keys_down.discard(key)

    def _reset_shortcuts(self, _event=None) -> None:
        self._keys_down.clear()

    def _metronome_arg(self) -> tuple[float, str, float] | None:
        if not self._metro_var.get():
            return None
        bpm = self.ctrl.view.grid_bpm or 120.0
        return (bpm, self.ctrl.view.grid_meter, self.ctrl.view.grid_offset)

    def _on_bpm_changed(self) -> None:
        try:
            bpm = float(max(40, min(240, int(self.bpm_var.get()))))
        except (ValueError, tk.TclError):
            self.bpm_var.set(int(round(self.ctrl.view.grid_bpm or 120.0)))
            return
        changed = abs(bpm - (self.ctrl.view.grid_bpm or 120.0)) > 1e-6
        self.ctrl.view.grid_bpm = bpm
        self.bpm_var.set(int(round(bpm)))
        self.ctrl._changed()
        self.refresh()
        if changed and self._metro_var.get() and self._play_mode is not None:
            self._restart_playback()

    def _on_meter_changed(self) -> None:
        raw = self.meter_var.get().strip()
        try:
            num, denom = player.parse_meter(raw)
        except ValueError:
            self.meter_var.set(self.ctrl.view.grid_meter)
            return
        normalized = f"{num}/{denom}"
        changed = normalized != self.ctrl.view.grid_meter
        self.ctrl.view.grid_meter = normalized
        self.meter_var.set(normalized)
        self.ctrl.refresh()
        self.refresh()
        if changed and self._metro_var.get() and self._play_mode is not None:
            self._restart_playback()

    def _on_metronome_toggled(self) -> None:
        if self._play_mode is not None:
            self._restart_playback()

    def _restart_playback(self) -> None:
        mode = self._play_mode
        if mode is None or not self._stop():
            return
        if mode == "melody":
            self._play_melody()
        else:
            self._play_source()

    def _play_melody(self) -> None:
        notes = self.ctrl.editor.notes
        if not notes:
            return
        if self._play_mode is not None and not self._stop():
            return
        t0 = self._start_pos()
        try:
            dur = player.play_melody(notes, t0, metronome=self._metronome_arg())
        except (OSError, RuntimeError, ValueError) as exc:
            log.exception("Staff melody playback failed")
            messagebox.showerror("재생 오류", str(exc), parent=self)
            return
        if dur > 0:
            self._play_mode = "melody"
            self._playhead_start(t0, dur)

    def _play_source(self) -> None:
        notes = self.ctrl.editor.notes
        if not notes or not self.ctrl.audio_path:
            return
        t0 = self._start_pos()
        end = max(n.end for n in notes)
        if end <= t0:
            return
        if self._play_mode is not None and not self._stop():
            return
        try:
            player.play_segment(
                self.ctrl.audio_path, t0, end, pad=0.0, metronome=self._metronome_arg(),
            )
        except (OSError, RuntimeError, ValueError) as exc:
            log.exception("Staff source playback failed")
            messagebox.showerror("재생 오류", str(exc), parent=self)
            return
        self._play_mode = "source"
        self._playhead_start(t0, end - t0)

    def set_track_name(self, name: str) -> None:
        self._track_lbl.configure(text=f"[{name}]" if name and not name.startswith("[") else name)

    def _stop(self) -> bool:
        try:
            player.stop()
        except RuntimeError as exc:
            messagebox.showerror("재생 오류", str(exc), parent=self)
            return False
        if self._ph_job:
            self._seek_t0 = self._cur_t
        self._play_mode = None
        self._playhead_stop()
        self._draw_seek_cursor()
        return True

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
            self._play_mode = None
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
        """재생선이 화면 중앙에 오도록 따라 스크롤."""
        cw = max(1, self.canvas.winfo_width())
        sr = str(self.canvas.cget("scrollregion")).split()
        total_w = float(sr[2]) if len(sr) >= 4 else 1.0
        if total_w > cw:
            frac = max(0.0, min(1.0, (x - cw * 0.5) / total_w))
            self.canvas.xview_moveto(frac)

    # ---------- 렌더 ----------

    def refresh(self) -> None:
        c = self.canvas
        self.meter_var.set(self.ctrl.view.grid_meter)
        self.bpm_var.set(int(round(self.ctrl.view.grid_bpm or 120.0)))
        self._playhead_stop()
        c.delete("all")
        self._hits = []
        notes = self.ctrl.editor.notes
        bpm = self.ctrl.view.grid_bpm or 120.0
        offset = self.ctrl.view.grid_offset
        t_end = max((n.end for n in notes), default=8.0) + 2.0
        width = int(render.PAD_X + t_end * render.PPS)
        c.configure(scrollregion=(0, 0, width, 240))

        render.draw_staff(c, width)
        render.draw_barlines(c, bpm, offset, t_end, meter=self.ctrl.view.grid_meter)
        if not notes:
            c.create_text(
                260, 185, text="빈 곳 더블클릭으로 음표를 추가할 수 있습니다",
                fill="#888888",
            )
            return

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

    def _hit_note(self, cx: float) -> object | None:
        best, dist = None, 14.0
        for x, n in self._hits:
            d = abs(x - cx)
            if d < dist:
                best, dist = n, d
        return best

    def _double_click(self, event) -> None:
        self._drag_note = None
        self._drag_changed = False
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        best = self._hit_note(cx)
        if best is not None:
            self.ctrl.edit_note_lyric(best, self.canvas)
            return
        bpm = self.ctrl.view.grid_bpm or 120.0
        beat = 60.0 / bpm
        step = beat / 4.0
        t = max(0.0, round(((cx - render.PAD_X) / render.PPS) / step) * step)
        midi = render.y_to_midi(cy)
        self.ctrl.editor.snapshot()
        n = self.ctrl.editor.add_note(t, t + beat * 0.5, midi)
        self.ctrl.sel = [n]
        self.ctrl._changed()
        self.refresh()
        player.play_tone(n.midi, 0.3)

    def _click(self, event) -> None:
        self.canvas.focus_set()
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        best = self._hit_note(cx)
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
