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


_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


_TIMBRE_LABELS = {
    "vocals": "보컬", "piano": "피아노", "guitar": "기타",
    "bass": "베이스", "drum": "드럼", "synth": "신스",
}


def _midi_name(midi: int) -> str:
    return f"{_NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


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
        self._seek_t0 = 0.0
        self._cur_t = 0.0
        self._dur = 0.0
        self._wall = 0.0
        self._base_bpm = 120.0
        self._bpm = 120.0
        self._px_per_sec = 70.0
        self._staff_mode = True
        self._note_hits: list[tuple] = []
        self._drag_state: dict | None = None
        self._suppress_reset = False

        bar = ttk.Frame(self, padding=(6, 4))
        bar.pack(fill="x")
        self.btn_play = RoundedButton(bar, text=tr("ens_play"), width=98, height=28, accent=True, command=self.play_all)
        self.btn_play.pack(side="left", padx=(0, 4))
        self.btn_audio = RoundedButton(bar, text=tr("ens_audio"), width=98, height=28, accent=True, command=self.play_audio_all)
        self.btn_audio.pack(side="left", padx=(0, 4))
        self.btn_stop = RoundedButton(bar, text=tr("ens_stop"), width=68, height=28, command=self.stop)
        self.btn_stop.pack(side="left", padx=(0, 4))

        self.speed_var = tk.StringVar(value="1.0x")
        self.speed_combo = ttk.Combobox(
            bar, textvariable=self.speed_var,
            values=["0.5x (1/2)", "0.75x", "1.0x", "1.25x", "1.5x", "2.0x (2/1)"],
            state="readonly", width=9,
        )
        self.speed_combo.pack(side="left", padx=(0, 4))

        self.meter_var = tk.StringVar(value="4/4")
        self.meter_combo = ttk.Combobox(
            bar, textvariable=self.meter_var,
            values=["4/4", "3/4", "6/8", "2/4"],
            state="readonly", width=4,
        )
        self.meter_combo.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
        self.meter_combo.pack(side="left", padx=(0, 4))

        ttk.Label(bar, text="BPM").pack(side="left", padx=(2, 2))
        self.bpm_var = tk.IntVar(value=120)
        self.bpm_spin = ttk.Spinbox(
            bar, from_=40, to=240, increment=5, width=4,
            textvariable=self.bpm_var, command=self._on_bpm_changed,
        )
        self.bpm_spin.bind("<Return>", lambda _e: self._on_bpm_changed())
        self.bpm_spin.pack(side="left", padx=(0, 4))

        self.btn_add = RoundedButton(bar, text=tr("ens_add"), width=90, height=28, command=self.add_track_file)
        self.btn_add.pack(side="left", padx=(0, 4))
        self.btn_load = RoundedButton(bar, text=tr("ens_load"), width=124, height=28, command=self.open_folder)
        self.btn_load.pack(side="left", padx=(0, 4))
        self.btn_export = RoundedButton(bar, text=tr("ens_export"), width=94, height=28, command=self.export_mix)
        self.btn_export.pack(side="left", padx=(0, 4))
        self.btn_mode = RoundedButton(bar, text=tr("ens_mode_roll"), width=96, height=28, command=self.toggle_view_mode)
        self.btn_mode.pack(side="left")
        self._buttons.extend([
            self.btn_play, self.btn_audio, self.btn_stop,
            self.btn_add, self.btn_load, self.btn_export, self.btn_mode,
        ])

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.ctrl_frame = ttk.Frame(body, width=250)
        self.ctrl_frame.pack_propagate(False)
        self.ctrl_frame.pack(side="left", fill="y", padx=(4, 4))
        self.canvas = tk.Canvas(body, bg=self._colors["input"], highlightthickness=0)
        vsb = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        hsb = ttk.Scrollbar(body, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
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
            mult = max(0.25, min(4.0, float(raw)))
        except ValueError:
            mult = 1.0
        bpm_ratio = max(40.0, float(self._bpm)) / max(40.0, float(self._base_bpm))
        return max(0.25, min(4.0, mult * bpm_ratio))

    def _on_bpm_changed(self) -> None:
        try:
            self._bpm = float(max(40, min(240, int(self.bpm_var.get()))))
        except (ValueError, tk.TclError):
            pass
        self.redraw()

    def toggle_view_mode(self) -> None:
        self._staff_mode = not self._staff_mode
        self.btn_mode.config(text=tr("ens_mode_roll" if self._staff_mode else "ens_mode_staff"))
        self._rebuild_controls()
        self.redraw()

    def add_track_file(self) -> None:
        paths = filedialog.askopenfilenames(
            filetypes=[("Audio/MIDI", "*.wav *.mp3 *.flac *.ogg *.mid"), ("All files", "*.*")]
        )
        if not paths:
            return
        from pathlib import Path
        from core import pipeline

        for path in paths:
            p = Path(path)
            tmp_trk = Track(name=p.stem, kind="melodic", work_dir=".", notes=[])
            tim = self._guess_timbre(tmp_trk)
            short_label = _TIMBRE_LABELS.get(tim, tim)
            short_prefix = p.stem if len(p.stem) <= 14 else p.stem[:14] + "…"
            work = str(p.with_suffix("")) + f"_track_{len(self._tracks) + 1}"
            prj = pipeline.analyze(str(p), work)
            if not self._tracks:
                self._base_bpm = float(getattr(prj, "bpm", 120.0) or 120.0)
                self._bpm = self._base_bpm
                self.bpm_var.set(int(round(self._bpm)))
            trk = Track(
                name=f"[{short_label}] {short_prefix}",
                kind="drum" if tim == "drum" else "melodic",
                work_dir=work,
                notes=list(prj.notes),
            )
            trk._timbre = tim  # type: ignore[attr-defined]
            self._tracks.append(trk)
        self._rebuild_controls()
        self.redraw()

    def set_single_project(self, project) -> None:
        if self._suppress_reset or not project or not getattr(project, "notes", None):
            return
        self._base_bpm = float(getattr(project, "bpm", 120.0) or 120.0)
        self._bpm = self._base_bpm
        self.bpm_var.set(int(round(self._bpm)))
        self._seek_t0 = 0.0
        self._tracks = [Track(name="Main / Vocals", kind="melodic", work_dir=project.work_dir, notes=list(project.notes))]
        self._rebuild_controls()
        self.redraw()

    def open_folder(self) -> None:
        folder = filedialog.askdirectory()
        if not folder:
            return
        sess = Session(folder)
        self._base_bpm = float(getattr(sess, "bpm", 120.0) or 120.0)
        self._bpm = self._base_bpm
        self.bpm_var.set(int(round(self._bpm)))
        self._seek_t0 = 0.0
        self._tracks = list(sess.tracks)
        self._rebuild_controls()
        self.redraw()

    def _guess_timbre(self, t: Track) -> str:
        cur = getattr(t, "_timbre", "")
        if cur:
            return cur
        low = t.name.lower()
        if t.kind == "drum" or "drum" in low or "드럼" in low:
            return "drum"
        if "bass" in low or "베이스" in low:
            return "bass"
        if "기타음" in low or "other" in low or "synth" in low:
            return "synth"
        if "guitar" in low or "기타" in low:
            return "guitar"
        if "piano" in low or "피아노" in low:
            return "piano"
        if "vocal" in low or "보컬" in low or "음성" in low:
            return "vocals"
        return "piano"

    def _rebuild_controls(self) -> None:
        for child in self.ctrl_frame.winfo_children():
            child.destroy()
        row_h = 88 if self._staff_mode else 56
        top_pad = tk.Frame(self.ctrl_frame, height=22, bg=self._colors["bg"])
        top_pad.pack(fill="x")
        for t in self._tracks:
            if not hasattr(t, "_volume"):
                t._volume = 1.0  # type: ignore[attr-defined]
            t._timbre = self._guess_timbre(t)  # type: ignore[attr-defined]
            row = ttk.Frame(self.ctrl_frame, height=row_h)
            row.pack_propagate(False)
            row.pack(fill="x")
            top_line = ttk.Frame(row)
            top_line.pack(fill="x", pady=(4, 2))
            ttk.Label(top_line, text=f"{t.name[:20]} ({len(t.notes)})").pack(side="left")

            bot_line = ttk.Frame(row)
            bot_line.pack(fill="x", pady=(0, 2))
            tim_var = tk.StringVar(value=t._timbre)  # type: ignore[attr-defined]
            cb = ttk.Combobox(
                bot_line, textvariable=tim_var,
                values=["piano", "guitar", "bass", "vocals", "synth", "drum"],
                state="readonly", width=7,
            )
            cb.bind("<<ComboboxSelected>>", lambda _e, trk=t, v=tim_var: self._set_timbre(trk, v.get()))
            cb.pack(side="left", padx=(0, 3))

            vol_var = tk.IntVar(value=int(round(t._volume * 100)))  # type: ignore[attr-defined]
            sp = ttk.Spinbox(
                bot_line, from_=0, to=150, increment=10, width=4, textvariable=vol_var,
                command=lambda trk=t, v=vol_var: setattr(trk, "_volume", v.get() / 100.0),
            )
            sp.pack(side="left", padx=(0, 3))

            m_btn = RoundedButton(bot_line, text="M", width=26, height=22, command=lambda trk=t: self._toggle_mute(trk))
            m_btn.apply_theme(self._colors, self._colors["bg"])
            m_btn.set_active(t.mute)
            m_btn.pack(side="left", padx=1)
            s_btn = RoundedButton(bot_line, text="S", width=26, height=22, command=lambda trk=t: self._solo(trk))
            s_btn.apply_theme(self._colors, self._colors["bg"])
            s_btn.pack(side="left", padx=1)
            e_btn = RoundedButton(bot_line, text="편집", width=36, height=22, command=lambda trk=t: self._edit_track(trk))
            e_btn.apply_theme(self._colors, self._colors["bg"])
            e_btn.pack(side="left", padx=1)
            x_btn = RoundedButton(bot_line, text="X", width=26, height=22, command=lambda trk=t: self._remove_track(trk))
            x_btn.apply_theme(self._colors, self._colors["bg"])
            x_btn.pack(side="left", padx=1)
            t._ui_mute_btn = m_btn  # type: ignore[attr-defined]

    def _edit_track(self, trk: Track) -> None:
        if self._main is None:
            return
        from models.project import Project

        prj = Project(
            source=trk.work_dir,
            work_dir=trk.work_dir,
            bpm=self._bpm,
            notes=trk.notes,
        )
        self._suppress_reset = True
        try:
            self._main._on_done(prj)
        finally:
            self._suppress_reset = False
        self._main.staff.set_track_name(trk.name)
        self._main.roll.set_track_name(trk.name)
        self._main.notebook.select(2)
        self._main.status.set(f"{trk.name} → 오선보/피아노롤 로드 완료")

    def _set_timbre(self, trk: Track, timbre: str) -> None:
        trk._timbre = timbre  # type: ignore[attr-defined]
        trk.kind = "drum" if timbre == "drum" else "melodic"
        lbl = _TIMBRE_LABELS.get(timbre, timbre)
        if trk.name.startswith("[") and "] " in trk.name:
            rest = trk.name.split("] ", 1)[1]
            trk.name = f"[{lbl}] {rest}"
        self._rebuild_controls()
        self.redraw()

    def _on_canvas_click(self, event) -> None:
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        for note, x0, y0, x1, y1 in self._note_hits:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                self._drag_state = {
                    "note": note, "start_y": cy, "orig_midi": note.midi, "changed": False,
                }
                player.play_tone(note.midi, 0.25)
                return
        self._drag_state = None
        pad_x = 56 if self._staff_mode else 12
        self._seek_t0 = max(0.0, (cx - pad_x) / self._px_per_sec)
        self.redraw()

    def _on_canvas_drag(self, event) -> None:
        if not self._drag_state:
            return
        cy = self.canvas.canvasy(event.y)
        dy = cy - self._drag_state["start_y"]
        new_midi = max(24, min(96, int(self._drag_state["orig_midi"] - round(dy / 4.0))))
        note = self._drag_state["note"]
        if new_midi != note.midi:
            note.midi = new_midi
            note.name = _midi_name(new_midi)
            self._drag_state["changed"] = True
            self.redraw()

    def _on_canvas_release(self, _event) -> None:
        if self._drag_state and self._drag_state.get("changed"):
            player.play_tone(self._drag_state["note"].midi, 0.3)
        self._drag_state = None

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
        tim = getattr(trk, "_timbre", trk.kind)
        vol = float(getattr(trk, "_volume", 1.0))
        player.play_mix([(tim, trk.notes, vol)], self._seek_t0, speed=self._speed())

    def play_all(self) -> None:
        active = [
            (getattr(t, "_timbre", t.kind), t.notes, float(getattr(t, "_volume", 1.0)))
            for t in self._tracks if not t.mute and t.notes
        ]
        if not active:
            return
        sp = self._speed()
        dur = player.play_mix(active, self._seek_t0, speed=sp)
        if dur > 0:
            self._t0, self._dur, self._wall = self._seek_t0, dur, time.monotonic()
            self._tick_playhead(sp)

    def play_audio_all(self) -> None:
        from pathlib import Path

        active = [t for t in self._tracks if not t.mute]
        wavs = [str(Path(t.work_dir) / "analysis.wav") for t in active]
        vols = [float(getattr(t, "_volume", 1.0)) for t in active]
        sp = self._speed()
        dur = player.play_audio_mix(wavs, self._seek_t0, speed=sp, volumes=vols)
        if dur > 0:
            self._t0, self._dur, self._wall = self._seek_t0, dur, time.monotonic()
            self._tick_playhead(sp)

    def export_mix(self) -> None:
        from pathlib import Path
        import webbrowser
        import soundfile as sf
        from export.export_html import export_score_html
        from multitrack.midi_merge import export_multi

        active_tracks = [t for t in self._tracks if not t.mute and t.notes]
        if not active_tracks:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".mid",
            initialfile="ensemble_mix",
            filetypes=[
                ("MIDI 파일", "*.mid"),
                ("웹 악보 (HTML)", "*.html"),
                ("WAV 원음 합주", "*.wav"),
            ],
        )
        if not path:
            return
        sp = self._speed()
        if path.lower().endswith(".wav"):
            wavs = [str(Path(t.work_dir) / "analysis.wav") for t in active_tracks]
            vols = [float(getattr(t, "_volume", 1.0)) for t in active_tracks]
            buf, sr = player.mix_audio_files(wavs, 0.0, speed=sp, volumes=vols)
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
                nt = Track(name=t.name, kind=t.kind, work_dir=t.work_dir, notes=adj)
                nt._timbre = getattr(t, "_timbre", "piano")  # type: ignore[attr-defined]
                scaled.append(nt)
            if path.lower().endswith(".html"):
                from tkinter import messagebox

                choice = messagebox.askyesnocancel(
                    "웹 악보 분할",
                    "긴 악보를 8마디 단위 파일(p01, p02...)로 분할 저장할까요?\n\n"
                    "예: 여러 HTML 파일로 분할 저장\n"
                    "아니요: 1개 파일에 8마디씩 자동 줄바꿈 저장",
                    parent=self,
                )
                if choice is None:
                    return
                outs = export_score_html(
                    scaled, path, bpm=self._bpm * sp, meter=self.meter_var.get(),
                    measures_per_page=8, split_files=bool(choice),
                )
                if outs:
                    webbrowser.open(Path(outs[0]).resolve().as_uri())
            else:
                export_multi(scaled, path, self._bpm * sp)

    def stop(self) -> None:
        player.stop()
        if self._ph_job:
            self.after_cancel(self._ph_job)
            self._ph_job = None
            self._seek_t0 = self._cur_t
        self.canvas.delete("playhead")
        self.redraw()

    def _tick_playhead(self, speed: float = 1.0) -> None:
        elapsed = time.monotonic() - self._wall
        if elapsed >= self._dur:
            self.canvas.delete("playhead")
            self._ph_job = None
            self.redraw()
            return
        self._cur_t = self._t0 + elapsed * speed
        pad_x = 56 if self._staff_mode else 12
        row_h = 88 if self._staff_mode else 56
        x = pad_x + self._cur_t * self._px_per_sec
        self.canvas.delete("playhead")
        self.canvas.create_line(x, 0, x, max(240, len(self._tracks) * row_h + 28), fill="#EF4444", width=2, tags="playhead")
        cw = max(1, self.canvas.winfo_width())
        sr = str(self.canvas.cget("scrollregion")).split()
        total_w = float(sr[2]) if len(sr) >= 4 else 1.0
        if total_w > cw:
            frac = max(0.0, min(1.0, (x - cw * 0.5) / total_w))
            self.canvas.xview_moveto(frac)
        self._ph_job = self.after(50, lambda: self._tick_playhead(speed))

    def redraw(self) -> None:
        self.canvas.delete("all")
        self._note_hits.clear()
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

        beats_num = int(self.meter_var.get().split("/")[0])
        sec_per_measure = (60.0 / max(40.0, self._bpm)) * beats_num
        m_idx = 1
        t_cur = 0.0
        while t_cur <= max_t + sec_per_measure:
            x = pad_x + t_cur * self._px_per_sec
            self.canvas.create_line(x, 0, x, total_h, fill=c["border"], dash=(3, 3))
            self.canvas.create_text(x + 4, 6, text=f"{m_idx}", fill=c["muted"], anchor="nw", font=("Malgun Gothic", 7, "bold"))
            m_idx += 1
            t_cur += sec_per_measure

        palette = list(TRACK_COLORS.values())
        for idx, t in enumerate(self._tracks):
            y0 = 22 + idx * row_h
            fallback_col = palette[idx % len(palette)]
            tim = getattr(t, "_timbre", self._guess_timbre(t))
            col = c["muted"] if t.mute else TRACK_COLORS.get(tim, fallback_col)
            self.canvas.create_rectangle(4, y0, total_w - 4, y0 + row_h - 8, outline=c["border"], fill=c["panel"])
            self.canvas.create_text(10, y0 + 4, text=t.name, fill=c["fg"], anchor="nw", font=("Malgun Gothic", 8, "bold"))
            if self._staff_mode:
                gap = 7
                staff_top = y0 + 24
                for line_i in range(5):
                    ly = staff_top + line_i * gap
                    self.canvas.create_line(10, ly, total_w - 8, ly, fill=c["muted"])
                clef_ch = "\U0001d122" if tim == "bass" else ("\u266b" if tim == "drum" else "\U0001d11e")
                self.canvas.create_text(24, staff_top + 2 * gap, text=clef_ch, font=("Segoe UI Symbol", 20), fill=c["fg"])
                base_diatonic = (2 * 7 + 4) if tim == "bass" else BOTTOM_E4
                bottom_y = staff_top + 4 * gap
                for n in t.notes:
                    nx = pad_x + n.start * self._px_per_sec
                    d, sharp = diatonic(n.midi)
                    ny = max(y0 + 10, min(y0 + row_h - 14, bottom_y - (d - base_diatonic) * (gap / 2)))
                    self.canvas.create_oval(nx - 4, ny - 3, nx + 4, ny + 3, fill=col, outline=col)
                    self.canvas.create_line(nx + 4, ny, nx + 4, ny - 16, fill=col, width=1.5)
                    self._note_hits.append((n, nx - 7, ny - 18, nx + 7, ny + 6))
                    if sharp:
                        self.canvas.create_text(nx - 8, ny, text="#", fill=col, font=("Malgun Gothic", 7))
            else:
                for n in t.notes:
                    nx0 = pad_x + n.start * self._px_per_sec
                    nx1 = max(nx0 + 4, pad_x + n.end * self._px_per_sec)
                    ny = y0 + 42 - max(6, min(32, int((n.midi - 36) * 0.6)))
                    self.canvas.create_rectangle(nx0, ny, nx1, ny + 6, fill=col, outline="")
                    self._note_hits.append((n, nx0 - 2, ny - 4, nx1 + 2, ny + 10))

        sx = pad_x + self._seek_t0 * self._px_per_sec
        self.canvas.create_line(sx, 0, sx, total_h, fill="#EF4444", width=2)
