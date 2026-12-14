"""악기별 다중 스코어 표시 및 동시 연주(합주) 패널."""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog, ttk

from multitrack.session import Session, Track
from playback import player
from ui.i18n import t as tr
from ui.theme import THEMES, RoundedButton

TRACK_COLORS = {
    "vocals": "#4F9CF9",
    "piano": "#10B981",
    "guitar": "#F59E0B",
    "bass": "#A855F7",
    "drums": "#EF4444",
    "other": "#38BDF8",
}


class EnsemblePanel(ttk.Frame):
    """모든 악기 트랙을 세로로 정렬 표시하고 동시 연주(Mute/Solo)를 제어한다."""

    def __init__(self, parent, main_win=None):
        super().__init__(parent)
        self._main = main_win
        self._colors = THEMES["다크"]
        self._tracks: list[Track] = []
        self._buttons: list[RoundedButton] = []
        self._ph_job = None
        self._t0 = 0.0
        self._dur = 0.0
        self._wall = 0.0
        self._px_per_sec = 70.0

        bar = ttk.Frame(self, padding=(6, 4))
        bar.pack(fill="x")
        self.btn_play = RoundedButton(bar, text=tr("ens_play"), width=116, height=28, accent=True, command=self.play_all)
        self.btn_play.pack(side="left", padx=(0, 6))
        self.btn_stop = RoundedButton(bar, text=tr("ens_stop"), width=86, height=28, command=self.stop)
        self.btn_stop.pack(side="left", padx=(0, 6))
        self.btn_add = RoundedButton(bar, text=tr("ens_add"), width=110, height=28, command=self.add_track_file)
        self.btn_add.pack(side="left", padx=(0, 6))
        self.btn_load = RoundedButton(bar, text=tr("ens_load"), width=156, height=28, command=self.open_folder)
        self.btn_load.pack(side="left")
        self._buttons.extend([self.btn_play, self.btn_stop, self.btn_add, self.btn_load])

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.ctrl_frame = ttk.Frame(body, width=180)
        self.ctrl_frame.pack(side="left", fill="y", padx=(4, 4))
        self.canvas = tk.Canvas(body, bg=self._colors["input"], highlightthickness=0)
        hsb = ttk.Scrollbar(body, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=hsb.set)
        hsb.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.redraw()

    def apply_theme(self, colors: dict[str, str]) -> None:
        self._colors = colors
        for b in self._buttons:
            b.apply_theme(colors, colors["bg"])
        self.canvas.configure(bg=colors["input"])
        self.redraw()

    def apply_language(self) -> None:
        self.btn_play.config(text=tr("ens_play"))
        self.btn_stop.config(text=tr("ens_stop"))
        self.btn_add.config(text=tr("ens_add"))
        self.btn_load.config(text=tr("ens_load"))
        self.redraw()

    def add_track_file(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[("Audio/MIDI", "*.wav *.mp3 *.flac *.ogg *.mid"), ("All files", "*.*")]
        )
        if not path:
            return
        from pathlib import Path
        from core import pipeline

        p = Path(path)
        work = str(p.with_suffix("")) + f"_track_{len(self._tracks) + 1}"
        prj = pipeline.analyze(str(p), work)
        self._tracks.append(
            Track(name=p.stem[:18], kind="melodic", work_dir=work, notes=list(prj.notes))
        )
        self._rebuild_controls()
        self.redraw()

    def set_single_project(self, project) -> None:
        if not project or not getattr(project, "notes", None):
            return
        self._tracks = [Track(name="Main / Vocals", kind="melodic", work_dir=project.work_dir, notes=list(project.notes))]
        self._rebuild_controls()
        self.redraw()

    def open_folder(self) -> None:
        folder = filedialog.askdirectory()
        if not folder:
            return
        sess = Session(folder)
        self._tracks = list(sess.tracks)
        self._rebuild_controls()
        self.redraw()

    def _rebuild_controls(self) -> None:
        for child in self.ctrl_frame.winfo_children():
            child.destroy()
        for t in self._tracks:
            row = ttk.Frame(self.ctrl_frame)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=f"{t.name} ({len(t.notes)})", width=16).pack(side="left")
            m_btn = RoundedButton(row, text="M", width=28, height=24, command=lambda trk=t: self._toggle_mute(trk))
            m_btn.apply_theme(self._colors, self._colors["bg"])
            m_btn.pack(side="left", padx=2)
            s_btn = RoundedButton(row, text="S", width=28, height=24, command=lambda trk=t: self._solo(trk))
            s_btn.apply_theme(self._colors, self._colors["bg"])
            s_btn.pack(side="left", padx=2)
            t._ui_mute_btn = m_btn  # type: ignore[attr-defined]

    def _toggle_mute(self, trk: Track) -> None:
        trk.mute = not trk.mute
        btn = getattr(trk, "_ui_mute_btn", None)
        if btn:
            btn.set_active(trk.mute)
        self.redraw()

    def _solo(self, trk: Track) -> None:
        self.stop()
        player.play_mix([(trk.kind, trk.notes)], 0.0)

    def play_all(self) -> None:
        active = [(t.kind, t.notes) for t in self._tracks if not t.mute and t.notes]
        if not active:
            return
        dur = player.play_mix(active, 0.0)
        if dur > 0:
            self._t0, self._dur, self._wall = 0.0, dur, time.monotonic()
            self._tick_playhead()

    def stop(self) -> None:
        player.stop()
        if self._ph_job:
            self.after_cancel(self._ph_job)
            self._ph_job = None
        self.canvas.delete("playhead")

    def _tick_playhead(self) -> None:
        elapsed = time.monotonic() - self._wall
        if elapsed >= self._dur:
            self.canvas.delete("playhead")
            self._ph_job = None
            return
        x = 12 + (self._t0 + elapsed) * self._px_per_sec
        self.canvas.delete("playhead")
        self.canvas.create_line(x, 0, x, max(240, len(self._tracks) * 56 + 20), fill="#EF4444", width=2, tags="playhead")
        self._ph_job = self.after(50, self._tick_playhead)

    def redraw(self) -> None:
        self.canvas.delete("all")
        c = self._colors
        if not self._tracks:
            self.canvas.create_text(220, 110, text=tr("ens_empty"), fill=c["muted"], font=("Malgun Gothic", 9))
            return
        max_t = max((n.end for t in self._tracks for n in t.notes), default=10.0)
        total_w = max(600, int(max_t * self._px_per_sec) + 40)
        total_h = max(240, len(self._tracks) * 56 + 24)
        self.canvas.configure(scrollregion=(0, 0, total_w, total_h))

        for sec in range(0, int(max_t) + 2, 2):
            x = 12 + sec * self._px_per_sec
            self.canvas.create_line(x, 0, x, total_h, fill=c["border"], dash=(2, 4))
            self.canvas.create_text(x + 4, 8, text=f"{sec}s", fill=c["muted"], anchor="nw", font=("Malgun Gothic", 7))

        for idx, t in enumerate(self._tracks):
            y0 = 22 + idx * 56
            col = c["muted"] if t.mute else TRACK_COLORS.get(t.name.lower(), c["accent"])
            self.canvas.create_rectangle(4, y0, total_w - 4, y0 + 48, outline=c["border"], fill=c["panel"])
            self.canvas.create_text(10, y0 + 6, text=t.name, fill=c["fg"], anchor="nw", font=("Malgun Gothic", 8, "bold"))
            for n in t.notes:
                nx0 = 12 + n.start * self._px_per_sec
                nx1 = max(nx0 + 4, 12 + n.end * self._px_per_sec)
                ny = y0 + 42 - max(6, min(32, int((n.midi - 36) * 0.6)))
                self.canvas.create_rectangle(nx0, ny, nx1, ny + 6, fill=col, outline="")
