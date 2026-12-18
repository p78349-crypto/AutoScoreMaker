"""Piano Roll 패널: 툴바 + 뷰 + 컨트롤러 조립 위젯."""

import logging
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from models.note import Note
from pianoroll.controller import PianoRollController
from pianoroll.editor import NoteEditor
from pianoroll.view import PianoRollView, RULER_H
from playback import player

log = logging.getLogger(__name__)

HELP = (
    "드래그:이동 | 빈곳더블클릭:추가 | Ctrl+D:복제 | ←→:1/16 | ↑↓:반음 | M:병합 | Del:삭제 | "
    "F4:멜로디 | F5:원본 | Space:선택원본 | Ctrl+Z:취소"
)


class PianoRollPanel(ttk.Frame):
    """main_window에 붙이는 단일 위젯."""

    def __init__(
        self,
        parent,
        on_change: Callable[[], None] = lambda: None,
    ):
        super().__init__(parent)
        self.editor = NoteEditor()

        bar = ttk.Frame(self, padding=(4, 2))
        bar.pack(fill="x")
        ttk.Button(
            bar, text="줌 +", width=6,
            command=lambda: self.ctrl.zoom(1.25),
        ).pack(side="left")
        ttk.Button(
            bar, text="줌 -", width=6,
            command=lambda: self.ctrl.zoom(0.8),
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="실행취소", width=8,
            command=lambda: self.ctrl._undo(None),
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="▶ 멜로디 연주", width=12,
            command=self._play_melody,
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="▶ 원본 연주", width=11,
            command=self._play_source,
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="■ 정지", width=7,
            command=self._stop,
        ).pack(side="left")
        self._track_lbl = ttk.Label(
            bar, text="", font=("Malgun Gothic", 9, "bold"),
            foreground="#4F9CF9",
        )
        self._track_lbl.pack(side="left", padx=6)
        ttk.Button(
            bar, text="음표 교체", width=9,
            command=self.replace_selected,
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="🔧 자동 보정", width=11,
            command=self._auto_fix,
        ).pack(side="left", padx=6)
        ttk.Button(
            bar, text="🧭 검수 도우미", width=12,
            command=self._open_wizard,
        ).pack(side="left")
        self.meter_var = tk.StringVar(value="4/4")
        self.meter_combo = ttk.Combobox(
            bar, textvariable=self.meter_var,
            values=["4/4", "3/4", "6/8", "2/4", "5/4", "7/8", "9/8", "12/8"],
            state="normal", width=5,
        )
        self.meter_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_meter_changed())
        self.meter_combo.bind("<Return>", lambda _e: self._on_meter_changed())
        self.meter_combo.bind("<FocusOut>", lambda _e: self._on_meter_changed())
        self.meter_combo.pack(side="left", padx=(6, 2))
        ttk.Label(bar, text="BPM").pack(side="left", padx=(4, 2))
        self.bpm_var = tk.IntVar(value=120)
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
        self.chk_metro.pack(side="left", padx=(2, 0))
        ttk.Label(
            self, text=HELP, font=("", 8), foreground="#666",
        ).pack(anchor="w", padx=8)

        self.view = PianoRollView(self)
        self.view.frame.pack(fill="both", expand=True)
        self.ctrl = PianoRollController(
            self.view, self.editor, on_change,
        )
        self.ctrl._panel = self
        self._ph = None
        self._ph_job = None
        self._play_mode: str | None = None
        self._keys_down: set[str] = set()
        self._t0 = 0.0
        self._seek_t0 = 0.0
        self._cur_t = 0.0
        self._dur = 0.0
        self._wall = 0.0

        c = self.view.canvas
        c.bind("<KeyPress-F4>", lambda e: self._shortcut_play("melody", e))
        c.bind("<KeyRelease-F4>", lambda e: self._shortcut_release("F4"))
        c.bind("<KeyPress-F5>", lambda e: self._shortcut_play("source", e))
        c.bind("<KeyRelease-F5>", lambda e: self._shortcut_release("F5"))
        c.bind("<FocusOut>", self._reset_shortcuts)
        root = self.winfo_toplevel()
        root.bind("<KeyPress-F4>", lambda e: self._root_shortcut_play("melody", e), add="+")
        root.bind("<KeyRelease-F4>", lambda e: self._root_shortcut_release("F4"), add="+")
        root.bind("<KeyPress-F5>", lambda e: self._root_shortcut_play("source", e), add="+")
        root.bind("<KeyRelease-F5>", lambda e: self._root_shortcut_release("F5"), add="+")
        root.bind("<FocusOut>", self._root_reset_shortcuts, add="+")

    def set_audio(self, wav_path: str) -> None:
        """원본(분석용) WAV 경로 지정."""
        self.ctrl.audio_path = wav_path

    def replace_selected(self) -> None:
        """선택 음표를 음이름(C4/F#5 등)으로 교체."""
        if not self.ctrl.sel:
            messagebox.showinfo(
                "음표 교체", "먼저 교체할 음표를 선택하세요."
            )
            return
        from tkinter import simpledialog

        from models.note import name_to_midi

        cur = self.ctrl.sel[0].name
        text = simpledialog.askstring(
            "음표 교체",
            f"새 음표 입력 ({cur}):\n예) C4, F#5, Bb3",
            initialvalue=cur,
            parent=self,
        )
        if text is None:
            return
        try:
            midi = name_to_midi(text)
        except ValueError as e:
            messagebox.showerror("음표 교체", str(e))
            return
        self.editor.snapshot()
        self.editor.replace(self.ctrl.sel, midi)
        self.ctrl._changed()
        self.ctrl._play_tone()

    def _auto_fix(self) -> None:
        """원클릭 수리: 잡음 제거 + 옥타브 보정 (undo 가능)."""
        from reviewer.auto_fix import auto_fix

        if not self.editor.notes:
            return
        notes, report = auto_fix(self.editor.notes)
        self.apply_notes(notes)
        self.ctrl.on_change()
        messagebox.showinfo(
            "자동 보정",
            report + "\n(Ctrl+Z로 되돌릴 수 있습니다)",
        )

    def _open_wizard(self) -> None:
        """의심 음표 하나씩 듣고 버튼으로 고치기."""
        from reviewer.wizard import ReviewWizard

        if not self.editor.notes:
            return
        ReviewWizard(self, self.ctrl)

    def set_track_name(self, name: str) -> None:
        self._track_lbl.configure(text=f"[{name}]" if name and not name.startswith("[") else name)

    def set_notes(self, notes: list[Note]) -> None:
        """분석 결과 로드 (undo 초기화, 범위 재계산)."""
        self._playhead_stop()
        self._play_mode = None
        self._seek_t0 = 0.0
        self.bpm_var.set(int(round(self.view.grid_bpm or 120.0)))
        self.editor.set_notes(notes)
        self.view.fit_range(self.editor.notes)
        self.ctrl.sel = []
        self.ctrl.refresh()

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
        if event.state & (0x0001 | 0x0004 | alt_mask) or not self.view.canvas.winfo_ismapped():
            return None
        key = "F4" if mode == "melody" else "F5"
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
        bpm = self.view.grid_bpm or 120.0
        return (bpm, self.view.grid_meter, self.view.grid_offset)

    def _on_bpm_changed(self) -> None:
        try:
            bpm = float(max(40, min(240, int(self.bpm_var.get()))))
        except (ValueError, tk.TclError):
            self.bpm_var.set(int(round(self.view.grid_bpm or 120.0)))
            return
        changed = abs(bpm - (self.view.grid_bpm or 120.0)) > 1e-6
        self.view.grid_bpm = bpm
        self.bpm_var.set(int(round(bpm)))
        self.ctrl._changed()
        if changed and self._metro_var.get() and self._play_mode is not None:
            self._restart_playback()

    def _on_meter_changed(self) -> None:
        raw = self.meter_var.get().strip()
        try:
            num, denom = player.parse_meter(raw)
        except ValueError:
            self.meter_var.set(self.view.grid_meter)
            return
        normalized = f"{num}/{denom}"
        changed = normalized != self.view.grid_meter
        self.view.grid_meter = normalized
        self.meter_var.set(normalized)
        self.ctrl._changed()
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
        notes = self.editor.notes
        if not notes:
            return
        if self._play_mode is not None and not self._stop():
            return
        t0 = self._start_pos()
        try:
            dur = player.play_melody(notes, t0, metronome=self._metronome_arg())
        except (OSError, RuntimeError, ValueError) as exc:
            log.exception("Piano roll melody playback failed")
            messagebox.showerror("재생 오류", str(exc), parent=self)
            return
        if dur > 0:
            self._play_mode = "melody"
            self._playhead_start(t0, dur)

    def _play_source(self) -> None:
        notes = self.editor.notes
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
            log.exception("Piano roll source playback failed")
            messagebox.showerror("재생 오류", str(exc), parent=self)
            return
        self._play_mode = "source"
        self._playhead_start(t0, end - t0)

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
        return True

    def _playhead_start(self, t0: float, dur: float) -> None:
        self._playhead_stop()
        self._t0, self._dur, self._cur_t = t0, dur, t0
        self._wall = time.time()
        h = max(self.view.height, self.view.canvas.winfo_height())
        x = self.view.x(t0)
        self._ph = self.view.canvas.create_line(x, RULER_H, x, h, fill="#cc0000", width=2, tags="playhead")
        self._tick()

    def _playhead_stop(self) -> None:
        if self._ph_job:
            self.after_cancel(self._ph_job)
            self._ph_job = None
        self.view.canvas.delete("playhead")
        self._ph = None

    def _tick(self) -> None:
        elapsed = time.time() - self._wall
        if elapsed >= self._dur:
            self._play_mode = None
            self._playhead_stop()
            return
        t = self._t0 + elapsed
        self._cur_t = t
        x = self.view.x(t)
        h = max(self.view.height, self.view.canvas.winfo_height())
        if self._ph:
            self.view.canvas.coords(self._ph, x, RULER_H, x, h)
        self._follow(x)
        self._ph_job = self.after(50, self._tick)

    def _follow(self, x: float) -> None:
        """재생선이 화면 중앙에 오도록 따라 스크롤."""
        cw = max(1, self.view.canvas.winfo_width())
        sr = str(self.view.canvas.cget("scrollregion")).split()
        total_w = float(sr[2]) if len(sr) >= 4 else 1.0
        if total_w > cw:
            frac = max(0.0, min(1.0, (x - cw * 0.5) / total_w))
            self.view.canvas.xview_moveto(frac)

    def apply_notes(self, notes: list[Note]) -> None:
        """undo 가능한 일괄 교체 (양자화 등)."""
        self.editor.snapshot()
        self.editor.notes = list(notes)
        self.ctrl.sel = []
        self.ctrl.refresh()

    def get_notes(self) -> list[Note]:
        return list(self.editor.notes)
