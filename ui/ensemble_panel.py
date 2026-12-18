"""악기별 다중 스코어 표시 및 미디 연주(합주) 패널."""
from __future__ import annotations

import time
import logging
import sys
import tkinter as tk
import threading
import queue
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkinter import filedialog, messagebox, ttk
from typing import Literal

from multitrack.session import Session, Track
from playback import player
from staffview.render import BOTTOM_E4, diatonic
from ui.i18n import t as tr
from ui.theme import THEMES, RoundedButton

log = logging.getLogger(__name__)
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
    """모든 악기 트랙을 세로로 정렬 표시하고 미디 연주(Mute/Solo)를 제어한다."""

    def __init__(self, parent, main_win=None):
        super().__init__(parent)
        self._main = main_win
        self._colors = THEMES["다크"]
        self._tracks: list[Track] = []
        self._buttons: list[RoundedButton] = []
        self._ph_job = None
        self._play_mode: Literal["midi", "audio"] | None = None
        self._play_speed = 1.0
        self._space_down = False
        self._f8_down = False
        self._t0 = 0.0
        self._seek_t0 = 0.0
        self._cur_t = 0.0
        self._dur = 0.0
        self._wall = 0.0
        self._add_queue: queue.Queue = queue.Queue()
        self._adding = False
        self._add_job = None
        self._add_errors = []
        self._add_entries = []
        self._add_first_index = None
        self._base_bpm = 120.0
        self._bpm = 120.0
        self._meter = "4/4"
        self._metronome = False
        self._px_per_sec = 70.0
        self._staff_mode = True
        self._note_hits: list[tuple] = []
        self._drag_state: dict | None = None
        self._suppress_reset = False
        self._editing_track: Track | None = None

        bar = ttk.Frame(self, padding=(6, 4))
        bar.pack(fill="x")
        self.btn_play = RoundedButton(bar, text=tr("ens_play"), width=90, height=28, accent=True, command=self.play_all)
        self.btn_play.pack(side="left", padx=(0, 3))
        self.btn_audio = RoundedButton(bar, text=tr("ens_audio"), width=90, height=28, accent=True, command=self.play_audio_all)
        self.btn_audio.pack(side="left", padx=(0, 3))
        self.btn_stop = RoundedButton(bar, text=tr("ens_stop"), width=62, height=28, command=self.stop)
        self.btn_stop.pack(side="left", padx=(0, 3))

        self.speed_var = tk.StringVar(value="1.0x")
        self.speed_combo = ttk.Combobox(
            bar, textvariable=self.speed_var,
            values=["0.5x (1/2)", "0.75x", "1.0x", "1.25x", "1.5x", "2.0x (2/1)"],
            state="readonly", width=9,
        )
        self.speed_combo.pack(side="left", padx=(0, 3))

        self.meter_var = tk.StringVar(value="4/4")
        self.meter_combo = ttk.Combobox(
            bar, textvariable=self.meter_var,
            values=["4/4", "3/4", "6/8", "2/4", "5/4", "7/8", "9/8", "12/8"],
            state="normal", width=5,
        )
        self.meter_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_meter_changed())
        self.meter_combo.bind("<Return>", lambda _e: self._on_meter_changed())
        self.meter_combo.bind("<FocusOut>", lambda _e: self._on_meter_changed())
        self.meter_combo.pack(side="left", padx=(0, 3))

        ttk.Label(bar, text="BPM").pack(side="left", padx=(2, 2))
        self.bpm_var = tk.IntVar(value=120)
        self.bpm_spin = ttk.Spinbox(
            bar, from_=40, to=240, increment=5, width=4,
            textvariable=self.bpm_var, command=self._on_bpm_changed,
        )
        self.bpm_spin.bind("<Return>", lambda _e: self._on_bpm_changed())
        self.bpm_spin.pack(side="left", padx=(0, 3))

        self.btn_metro = RoundedButton(bar, text=tr("ens_metro"), width=58, height=28, command=self._toggle_metronome)
        self.btn_metro.pack(side="left", padx=(0, 3))
        self.btn_add = RoundedButton(bar, text=tr("ens_add"), width=84, height=28, command=self.add_track_file)
        self.btn_add.pack(side="left", padx=(0, 3))
        self.btn_load = RoundedButton(bar, text=tr("ens_load"), width=116, height=28, command=self.open_folder)
        self.btn_load.pack(side="left", padx=(0, 3))
        self.btn_export = RoundedButton(bar, text=tr("ens_export"), width=86, height=28, command=self.export_mix)
        self.btn_export.pack(side="left", padx=(0, 3))
        self.btn_mode = RoundedButton(bar, text=tr("ens_mode_roll"), width=88, height=28, command=self.toggle_view_mode)
        self.btn_mode.pack(side="left")
        self._buttons.extend([
            self.btn_play, self.btn_audio, self.btn_stop, self.btn_metro,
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
        self.canvas.bind("<KeyPress-space>", self._space_playback)
        self.canvas.bind("<KeyRelease-space>", self._space_release)
        self.canvas.bind("<KeyPress-F8>", self._audio_shortcut_playback)
        self.canvas.bind("<KeyRelease-F8>", self._audio_shortcut_release)
        self.canvas.bind("<FocusOut>", self._reset_shortcut_keys)
        root = self.winfo_toplevel()
        root.bind("<KeyPress-space>", self._root_space_playback, add="+")
        root.bind("<KeyRelease-space>", self._root_space_release, add="+")
        root.bind("<KeyPress-F8>", self._root_audio_shortcut_playback, add="+")
        root.bind("<KeyRelease-F8>", self._root_audio_shortcut_release, add="+")
        root.bind("<FocusOut>", self._root_space_release, add="+")
        self.redraw()

    def _can_handle_root_space(self, event) -> bool:
        if not self.winfo_exists():
            return False
        widget = getattr(event, "widget", None)
        if widget is None or widget.winfo_toplevel() is not self.winfo_toplevel():
            return False
        if isinstance(widget, (tk.Entry, tk.Text, tk.Spinbox)) or widget.winfo_class() in (
            "TEntry", "TSpinbox", "TCombobox", "TButton", "Button",
            "Checkbutton", "TCheckbutton", "Radiobutton", "TRadiobutton",
        ):
            return False
        return bool(self.canvas.winfo_ismapped())

    def _root_space_playback(self, event):
        if not self._can_handle_root_space(event):
            return None
        return self._space_playback(event)

    def _root_space_release(self, event) -> None:
        if self.winfo_exists():
            self._reset_shortcut_keys(event)

    def _root_audio_shortcut_playback(self, event):
        if not self.winfo_exists():
            return None
        widget = getattr(event, "widget", None)
        if widget is None or widget.winfo_toplevel() is not self.winfo_toplevel():
            return None
        return self._audio_shortcut_playback(event)

    def _root_audio_shortcut_release(self, event) -> None:
        if self.winfo_exists():
            self._audio_shortcut_release(event)

    def _audio_shortcut_playback(self, event):
        alt_mask = 0x20000 if sys.platform == "win32" else 0x0008
        if event.state & (0x0001 | 0x0004 | alt_mask) or not self.canvas.winfo_ismapped():
            return None
        if not self._f8_down:
            self._f8_down = True
            if self._play_mode == "audio":
                self.stop()
            else:
                self.play_audio_all()
        return "break"

    def _audio_shortcut_release(self, _event) -> None:
        self._f8_down = False

    def _reset_shortcut_keys(self, _event) -> None:
        self._space_down = False
        self._f8_down = False

    def _space_playback(self, event):
        alt_mask = 0x20000 if sys.platform == "win32" else 0x0008
        if event.state & (0x0001 | 0x0004 | alt_mask) or not self.canvas.winfo_ismapped():
            return None
        if not self._space_down:
            self._space_down = True
            if self._play_mode == "midi":
                self.stop()
            elif self._play_mode is None:
                self.play_all()
        return "break"

    def _space_release(self, _event) -> None:
        self._space_down = False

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
        self.btn_metro.config(text=tr("ens_metro"))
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

    def _on_meter_changed(self) -> None:
        raw = self.meter_var.get().strip()
        try:
            num, denom = player.parse_meter(raw)
        except ValueError as exc:
            self.meter_var.set(self._meter)
            if self._main is not None:
                self._main.status.set(str(exc))
            return
        normalized = f"{num}/{denom}"
        changed = normalized != self._meter
        self._meter = normalized
        self.meter_var.set(normalized)
        self.redraw()
        if changed and self._metronome and self._play_mode is not None:
            self._restart_playback()

    def _toggle_metronome(self) -> None:
        self._metronome = not self._metronome
        self.btn_metro.set_active(self._metronome)
        if self._play_mode is not None:
            self._restart_playback()

    def _restart_playback(self) -> None:
        mode = self._play_mode
        if mode is None:
            return
        speed = self._play_speed
        remaining = max(0.0, self._dur - (time.monotonic() - self._wall))
        if not self.stop():
            return
        self._start_playback(mode, self._seek_t0, speed, remaining)

    def toggle_view_mode(self) -> None:
        self._staff_mode = not self._staff_mode
        self.btn_mode.config(text=tr("ens_mode_roll" if self._staff_mode else "ens_mode_staff"))
        self._rebuild_controls()
        self.redraw()

    def add_track_file(self) -> None:
        if self._adding:
            return
        paths = filedialog.askopenfilenames(
            filetypes=[("Audio/MIDI", "*.wav *.mp3 *.flac *.ogg *.mid"), ("All files", "*.*")]
        )
        if not paths:
            return
        self._adding = True
        self.btn_add.configure(state="disabled")
        self.btn_load.configure(state="disabled")
        from pathlib import Path
        self._add_errors = []
        self._add_entries = []
        self._add_first_index = None
        self._add_initial_count = len(self._tracks)
        self._add_paths = tuple(paths)
        self._add_window = tk.Toplevel(self)
        self._add_window.title(tr("analysis_progress"))
        self._add_window.geometry("650x240")
        self._add_list = tk.Listbox(self._add_window)
        self._add_list.pack(fill="both", expand=True, padx=8, pady=8)
        for path in paths:
            self._add_list.insert(tk.END, f"{tr('analysis_waiting')}: {Path(path).name}")
        if self._main is not None:
            self._main.status.set(f"악기 분석 중... (0/{len(paths)})")
        threading.Thread(
            target=self._add_track_worker,
            args=(tuple(paths), self._add_initial_count),
            daemon=True,
        ).start()
        self._add_job = self.after(100, self._poll_add_tracks)

    def _add_track_worker(self, paths: tuple[str, ...], initial_count: int) -> None:
        import os
        from pathlib import Path
        from core import ai_transcriber, pipeline

        engine_mode = getattr(self._main, "_engine_mode", "lite") if self._main else "lite"
        gpu_cnt = len(ai_transcriber.available_gpus()) if engine_mode == "ai" else 0
        max_w = max(2, gpu_cnt) if gpu_cnt > 0 else 2
        workers = max(1, min(len(paths), os.cpu_count() or 1, max_w))

        def analyze_one(index_path):
            index, path = index_path
            p = Path(path)
            self._add_queue.put(("started", index))
            work = str(p.with_suffix("")) + f"_track_{initial_count + index + 1}"
            prj = pipeline.analyze(
                str(p), work, engine_mode=engine_mode, track_index=index,
            )
            tmp_trk = Track(name=p.stem, kind="melodic", work_dir=".", notes=[])
            tim = self._guess_timbre(tmp_trk)
            short_label = _TIMBRE_LABELS.get(tim, tim)
            short_prefix = p.stem if len(p.stem) <= 14 else p.stem[:14] + "…"
            trk = Track(
                name=f"[{short_label}] {short_prefix}",
                kind="drum" if tim == "drum" else "melodic",
                work_dir=work,
                notes=list(prj.notes),
            )
            trk._timbre = tim  # type: ignore[attr-defined]
            return trk, prj

        try:
            total = len(paths)
            completed = 0
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {
                    executor.submit(analyze_one, (index, path)): index
                    for index, path in enumerate(paths)
                }
                for future in as_completed(futures):
                    completed += 1
                    try:
                        trk, prj = future.result()
                        self._add_queue.put(("done", futures[future], trk, prj, completed, total))
                    except Exception as exc:
                        log.exception("악기 분석 실패: %s", paths[futures[future]])
                        self._add_queue.put(("error", futures[future], str(exc), completed, total))
            self._add_queue.put(("finished",))
        except Exception as exc:
            log.exception("악기 분석 작업 실패")
            self._add_queue.put(("error", None, str(exc), 0, len(paths)))
            self._add_queue.put(("finished",))

    def _set_add_state(self, index, state):
        if index is None or not self._add_window.winfo_exists():
            return
        from pathlib import Path
        self._add_list.delete(index)
        self._add_list.insert(index, f"{state}: {Path(self._add_paths[index]).name}")

    def _poll_add_tracks(self) -> None:
        try:
            while True:
                item = self._add_queue.get_nowait()
                kind = item[0]
                if kind == "started":
                    self._set_add_state(item[1], tr("analysis_running"))
                elif kind == "done":
                    _, index, trk, prj, completed, total = item
                    self._set_add_state(index, tr("analysis_done"))
                    if self._add_initial_count == 0 and (
                        self._add_first_index is None or index < self._add_first_index
                    ):
                        self._add_first_index = index
                        self._base_bpm = float(getattr(prj, "bpm", 120.0) or 120.0)
                        self._bpm = self._base_bpm
                        self.bpm_var.set(int(round(self._bpm)))
                    later = next(
                        (old for old_index, old in sorted(self._add_entries) if old_index > index and old in self._tracks),
                        None,
                    )
                    if later is None:
                        self._tracks.append(trk)
                    else:
                        self._tracks.insert(self._tracks.index(later), trk)
                    self._add_entries.append((index, trk))
                    self._rebuild_controls()
                    self.redraw()
                    if self._main is not None:
                        self._main.status.set(f"악기 분석 중... ({completed}/{total})")
                elif kind == "error":
                    _, index, message, completed, total = item
                    self._set_add_state(index, tr("analysis_failed"))
                    name = self._add_paths[index] if index is not None else "작업"
                    self._add_errors.append(f"{name}: {message}")
                    if self._main is not None:
                        self._main.status.set(f"악기 분석 오류 ({completed}/{total}): {message}")
                elif kind == "finished":
                    self._adding = False
                    self._add_job = None
                    self.btn_add.configure(state="normal")
                    self.btn_load.configure(state="normal")
                    if self._main is not None:
                        self._main.status.set(tr("analysis_summary").format(
                            success=len(self._add_entries), failed=len(self._add_errors)
                        ))
                    if self._add_errors:
                        messagebox.showwarning("악기 분석 실패", "\n".join(self._add_errors), parent=self)
                    elif self._add_window.winfo_exists():
                        self._add_window.destroy()
                    return
        except queue.Empty:
            pass
        self._add_job = self.after(100, self._poll_add_tracks)

    def set_single_project(self, project) -> None:
        if self._suppress_reset or not project or not getattr(project, "notes", None):
            return
        self._editing_track = None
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
        self._editing_track = None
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

        self._editing_track = trk
        prj = Project(
            source=trk.work_dir,
            work_dir=trk.work_dir,
            bpm=self._bpm,
            notes=list(trk.notes),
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

    def sync_edited_project(self, project) -> None:
        """피아노롤/오선보에서 수정한 내용을 편집 중인 합주 트랙에 즉시 반영."""
        trk = self._editing_track
        if trk is None or trk not in self._tracks or project is None:
            return
        if getattr(project, "work_dir", None) != trk.work_dir:
            return
        trk.notes = list(project.notes)
        self._rebuild_controls()
        self.redraw()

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
        self.canvas.focus_set()
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        for note, x0, y0, x1, y1 in self._note_hits:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                if self._play_mode is not None and not self.stop():
                    return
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
        if not self.stop():
            return
        if self._editing_track is trk:
            self._editing_track = None
        self._tracks = [t for t in self._tracks if t is not trk]
        self._rebuild_controls()
        self.redraw()

    def _toggle_mute(self, trk: Track) -> None:
        mode = self._play_mode
        speed = self._play_speed
        remaining = max(0.0, self._dur - (time.monotonic() - self._wall)) if mode else 0.0
        if mode and not self.stop():
            return
        trk.mute = not trk.mute
        btn = getattr(trk, "_ui_mute_btn", None)
        if btn:
            btn.set_active(trk.mute)
        self.redraw()
        if mode:
            self._start_playback(mode, self._seek_t0, speed, remaining)

    def _solo(self, trk: Track) -> None:
        if not self.stop():
            return
        tim = getattr(trk, "_timbre", trk.kind)
        vol = float(getattr(trk, "_volume", 1.0))
        player.play_mix([(tim, trk.notes, vol)], self._seek_t0, speed=self._speed())

    def play_all(self) -> None:
        self._start_playback("midi", self._seek_t0, self._speed())

    def play_audio_all(self) -> None:
        self._start_playback("audio", self._seek_t0, self._speed())

    def _start_playback(
        self, mode: Literal["midi", "audio"], position: float, speed: float, remaining: float = 0.0,
    ) -> None:
        from pathlib import Path

        active = [t for t in self._tracks if not t.mute]
        if not active and remaining <= 0:
            return
        if self._play_mode is not None and not self.stop():
            return
        metro = (self._bpm, self._meter) if self._metronome else None
        try:
            if mode == "midi":
                tracks = [
                    (getattr(t, "_timbre", t.kind), t.notes, float(getattr(t, "_volume", 1.0)))
                    for t in active if t.notes
                ]
                dur = player.play_mix(tracks, position, speed=speed, metronome=metro) if tracks else 0.0
            else:
                wavs = [str(Path(t.work_dir) / "analysis.wav") for t in active]
                vols = [float(getattr(t, "_volume", 1.0)) for t in active]
                dur = player.play_audio_mix(
                    wavs, position, speed=speed, volumes=vols, metronome=metro,
                ) if active else 0.0
        except FileNotFoundError as exc:
            log.exception("Ensemble audio file not found")
            messagebox.showerror(
                tr("playback_error"), tr("audio_file_missing").format(path=exc.filename), parent=self,
            )
            return
        except (OSError, RuntimeError, ValueError) as exc:
            log.exception("Ensemble playback failed")
            messagebox.showerror(tr("playback_error"), str(exc), parent=self)
            return
        dur = max(dur, remaining)
        if dur > 0:
            self._play_mode, self._play_speed = mode, speed
            self._seek_t0 = self._cur_t = self._t0 = position
            self._dur, self._wall = dur, time.monotonic()
            self._tick_playhead(speed)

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
            try:
                buf, sr = player.mix_audio_files(wavs, 0.0, speed=sp, volumes=vols)
                if len(buf) > 0:
                    sf.write(path, buf, sr, subtype="PCM_16")
            except FileNotFoundError as exc:
                log.exception("Ensemble audio file not found")
                messagebox.showerror(
                    tr("playback_error"), tr("audio_file_missing").format(path=exc.filename), parent=self,
                )
            except (OSError, RuntimeError, ValueError) as exc:
                log.exception("Ensemble audio export failed")
                messagebox.showerror(tr("playback_error"), str(exc), parent=self)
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
                from core.chords import estimate_chords_for_tracks

                chords = estimate_chords_for_tracks(active_tracks, self._bpm * sp, self._meter)
                outs = export_score_html(
                    scaled, path, bpm=self._bpm * sp, meter=self._meter,
                    measures_per_page=8, split_files=bool(choice), chords=chords or None,
                )
                if outs:
                    webbrowser.open(Path(outs[0]).resolve().as_uri())
            else:
                export_multi(scaled, path, self._bpm * sp)

    def stop(self) -> bool:
        try:
            player.stop()
        except RuntimeError as exc:
            messagebox.showerror(tr("playback_error"), str(exc), parent=self)
            return False
        if self._ph_job:
            self.after_cancel(self._ph_job)
            self._ph_job = None
            elapsed = min(self._dur, max(0.0, time.monotonic() - self._wall))
            self._seek_t0 = self._cur_t = self._t0 + elapsed * self._play_speed
        self._play_mode = None
        self.canvas.delete("playhead")
        self.redraw()
        return True

    def _tick_playhead(self, speed: float = 1.0) -> None:
        elapsed = time.monotonic() - self._wall
        if elapsed >= self._dur:
            self.canvas.delete("playhead")
            self._ph_job = None
            self._play_mode = None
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

        beats_num, beats_denom = player.parse_meter(self._meter)
        sec_per_measure = (60.0 / max(40.0, self._bpm)) * (4.0 / beats_denom) * beats_num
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
