"""악기별 다중 스코어 표시 및 동시 연주(합주) 패널."""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog, ttk

from multitrack.session import Session, Track
from playback import player
from staffview.render import BOTTOM_E4, diatonic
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
        self._staff_mode = True

        bar = ttk.Frame(self, padding=(6, 4))
        bar.pack(fill="x")
        self.btn_play = RoundedButton(bar, text=tr("ens_play"), width=104, height=28, accent=True, command=self.play_all)
        self.btn_play.pack(side="left", padx=(0, 4))
        self.btn_audio = RoundedButton(bar, text=tr("ens_audio"), width=104, height=28, accent=True, command=self.play_audio_all)
        self.btn_audio.pack(side="left", padx=(0, 4))
        self.btn_stop = RoundedButton(bar, text=tr("ens_stop"), width=74, height=28, command=self.stop)
        self.btn_stop.pack(side="left", padx=(0, 6))

        self.speed_var = tk.StringVar(value="1.0x")
        self.speed_combo = ttk.Combobox(
            bar, textvariable=self.speed_var,
            values=["0.5x (1/2)", "0.75x", "1.0x", "1.25x", "1.5x", "2.0x (2/1)"],
            state="readonly", width=10,
        )
        self.speed_combo.pack(side="left", padx=(0, 6))

        self.btn_add = RoundedButton(bar, text=tr("ens_add"), width=98, height=28, command=self.add_track_file)
        self.btn_add.pack(side="left", padx=(0, 4))
        self.btn_load = RoundedButton(bar, text=tr("ens_load"), width=136, height=28, command=self.open_folder)
        self.btn_load.pack(side="left", padx=(0, 4))
        self.btn_export = RoundedButton(bar, text=tr("ens_export"), width=102, height=28, command=self.export_mix)
        self.btn_export.pack(side="left", padx=(0, 4))
        self.btn_mode = RoundedButton(bar, text=tr("ens_mode_roll"), width=104, height=28, command=self.toggle_view_mode)
        self.btn_mode.pack(side="left")
        self._buttons.extend([
            self.btn_play, self.btn_audio, self.btn_stop,
            self.btn_add, self.btn_load, self.btn_export, self.btn_mode,
        ])

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.ctrl_frame = ttk.Frame(body, width=215)
        self.ctrl_frame.pack_propagate(False)
        self.ctrl_frame.pack(side="left", fill="y", padx=(4, 4))
        self.canvas = tk.Canvas(body, bg=self._colors["input"], highlightthickness=0)
        vsb = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        hsb = ttk.Scrollbar(body, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.redraw()

    def apply_theme(self, colors: dict[str, str]) -> None:
        self._colors = colors
        for b in self._buttons:
            b.apply_theme(colors, colors["bg"])
        self.canvas.configure(bg=colors["input"])
        self._rebuild_controls()
        self.redraw()

    def apply_language(self) -> None:
        self.btn_play.config(text=tr("ens_play"))
        self.btn_audio.config(text=tr("ens_audio"))
        self.btn_stop.config(text=tr("ens_stop"))
        self.btn_add.config(text=tr("ens_add"))
        self.btn_load.config(text=tr("ens_load"))
        self.btn_export.config(text=tr("ens_export"))
        self.btn_mode.config(text=tr("ens_mode_roll" if self._staff_mode else "ens_mode_staff"))
        self.redraw()

    def _speed(self) -> float:
        raw = self.speed_var.get().split()[0].rstrip("x")
        try:
            return max(0.25, min(4.0, float(raw)))
        except ValueError:
            return 1.0

    def toggle_view_mode(self) -> None:
        self._staff_mode = not self._staff_mode
        self.btn_mode.config(text=tr("ens_mode_roll" if self._staff_mode else "ens_mode_staff"))
        self._rebuild_controls()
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
        row_h = 88 if self._staff_mode else 56
        top_pad = tk.Frame(self.ctrl_frame, height=22, bg=self._colors["bg"])
        top_pad.pack(fill="x")
        for t in self._tracks:
            row = ttk.Frame(self.ctrl_frame, height=row_h)
            row.pack_propagate(False)
            row.pack(fill="x")
            inner = ttk.Frame(row)
            inner.pack(anchor="w", pady=6)
            ttk.Label(inner, text=f"{t.name} ({len(t.notes)})", width=16).pack(side="left")
            m_btn = RoundedButton(inner, text="M", width=28, height=24, command=lambda trk=t: self._toggle_mute(trk))
            m_btn.apply_theme(self._colors, self._colors["bg"])
            m_btn.pack(side="left", padx=2)
            s_btn = RoundedButton(inner, text="S", width=28, height=24, command=lambda trk=t: self._solo(trk))
            s_btn.apply_theme(self._colors, self._colors["bg"])
            s_btn.pack(side="left", padx=2)
            x_btn = RoundedButton(inner, text="X", width=28, height=24, command=lambda trk=t: self._remove_track(trk))
            x_btn.apply_theme(self._colors, self._colors["bg"])
            x_btn.pack(side="left", padx=2)
            t._ui_mute_btn = m_btn  # type: ignore[attr-defined]

    def _remove_track(self, trk: Track) -> None:
        self.stop()
        self._tracks = [t for t in self._tracks if t is not trk]
        self._rebuild_controls()
        self.redraw()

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
        sp = self._speed()
        dur = player.play_mix(active, 0.0, speed=sp)
        if dur > 0:
            self._t0, self._dur, self._wall = 0.0, dur, time.monotonic()
            self._tick_playhead(sp)

    def play_audio_all(self) -> None:
        from pathlib import Path

        wavs = [
            str(Path(t.work_dir) / "analysis.wav")
            for t in self._tracks if not t.mute
        ]
        sp = self._speed()
        dur = player.play_audio_mix(wavs, 0.0, speed=sp)
        if dur > 0:
            self._t0, self._dur, self._wall = 0.0, dur, time.monotonic()
            self._tick_playhead(sp)

    def export_mix(self) -> None:
        from pathlib import Path
        import soundfile as sf
        from multitrack.midi_merge import export_multi

        active_tracks = [t for t in self._tracks if not t.mute and t.notes]
        if not active_tracks:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".mid",
            initialfile="ensemble_mix",
            filetypes=[("MIDI 파일", "*.mid"), ("WAV 원음 합주", "*.wav")],
        )
        if not path:
            return
        sp = self._speed()
        if path.lower().endswith(".wav"):
            wavs = [str(Path(t.work_dir) / "analysis.wav") for t in active_tracks]
            buf, sr = player.mix_audio_files(wavs, 0.0, speed=sp)
            if len(buf) > 0:
                sf.write(path, buf, sr, subtype="PCM_16")
        else:
            scaled = []
            for t in active_tracks:
                adj = [
                    type(n)(
                        start=n.start / sp, end=n.end / sp,
                        midi=n.midi, name=n.name,
                        confidence=n.confidence, lyric=getattr(n, "lyric", ""),
                    )
                    for n in t.notes
                ]
                scaled.append(Track(name=t.name, kind=t.kind, work_dir=t.work_dir, notes=adj))
            export_multi(scaled, path, 120.0 * sp)

    def stop(self) -> None:
        player.stop()
        if self._ph_job:
            self.after_cancel(self._ph_job)
            self._ph_job = None
        self.canvas.delete("playhead")

    def _tick_playhead(self, speed: float = 1.0) -> None:
        elapsed = time.monotonic() - self._wall
        if elapsed >= self._dur:
            self.canvas.delete("playhead")
            self._ph_job = None
            return
        pad_x = 56 if self._staff_mode else 12
        row_h = 88 if self._staff_mode else 56
        x = pad_x + (self._t0 + elapsed * speed) * self._px_per_sec
        self.canvas.delete("playhead")
        self.canvas.create_line(x, 0, x, max(240, len(self._tracks) * row_h + 28), fill="#EF4444", width=2, tags="playhead")
        self._ph_job = self.after(50, lambda: self._tick_playhead(speed))

    def redraw(self) -> None:
        self.canvas.delete("all")
        c = self._colors
        if not self._tracks:
            self.canvas.create_text(220, 110, text=tr("ens_empty"), fill=c["muted"], font=("Malgun Gothic", 9))
            return
        max_t = max((n.end for t in self._tracks for n in t.notes), default=10.0)
        pad_x = 56 if self._staff_mode else 12
        row_h = 88 if self._staff_mode else 56
        total_w = max(640, int(max_t * self._px_per_sec) + pad_x + 40)
        total_h = max(240, len(self._tracks) * row_h + 28)
        self.canvas.configure(scrollregion=(0, 0, total_w, total_h))

        for sec in range(0, int(max_t) + 2, 2):
            x = pad_x + sec * self._px_per_sec
            self.canvas.create_line(x, 0, x, total_h, fill=c["border"], dash=(2, 4))
            self.canvas.create_text(x + 4, 6, text=f"{sec}s", fill=c["muted"], anchor="nw", font=("Malgun Gothic", 7))

        palette = list(TRACK_COLORS.values())
        for idx, t in enumerate(self._tracks):
            y0 = 22 + idx * row_h
            fallback_col = palette[idx % len(palette)]
            col = c["muted"] if t.mute else TRACK_COLORS.get(t.name.lower(), fallback_col)
            self.canvas.create_rectangle(4, y0, total_w - 4, y0 + row_h - 8, outline=c["border"], fill=c["panel"])
            self.canvas.create_text(10, y0 + 4, text=t.name, fill=c["fg"], anchor="nw", font=("Malgun Gothic", 8, "bold"))
            if self._staff_mode:
                gap = 7
                staff_top = y0 + 24
                for line_i in range(5):
                    ly = staff_top + line_i * gap
                    self.canvas.create_line(10, ly, total_w - 8, ly, fill=c["muted"])
                self.canvas.create_text(24, staff_top + 2 * gap, text="\U0001d11e", font=("Segoe UI Symbol", 22), fill=c["fg"])
                bottom_y = staff_top + 4 * gap
                for n in t.notes:
                    nx = pad_x + n.start * self._px_per_sec
                    d, sharp = diatonic(n.midi)
                    ny = max(y0 + 10, min(y0 + row_h - 14, bottom_y - (d - BOTTOM_E4) * (gap / 2)))
                    self.canvas.create_oval(nx - 4, ny - 3, nx + 4, ny + 3, fill=col, outline=col)
                    self.canvas.create_line(nx + 4, ny, nx + 4, ny - 16, fill=col, width=1.5)
                    if sharp:
                        self.canvas.create_text(nx - 8, ny, text="#", fill=col, font=("Malgun Gothic", 7))
            else:
                for n in t.notes:
                    nx0 = pad_x + n.start * self._px_per_sec
                    nx1 = max(nx0 + 4, pad_x + n.end * self._px_per_sec)
                    ny = y0 + 42 - max(6, min(32, int((n.midi - 36) * 0.6)))
                    self.canvas.create_rectangle(nx0, ny, nx1, ny + 6, fill=col, outline="")
