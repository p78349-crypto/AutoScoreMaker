# encoding: utf-8
"""A/B 구간 검수·파형 동기화 독립 창(Toplevel)."""
from __future__ import annotations

import threading
import time
import tkinter as tk
import wave
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Callable

import numpy as np

from ab_review.canvas_view import draw_dual_waveform
from ab_review.master_mixer import (
    build_ab_loop_buffer,
    play_pcm_async,
    stop_audio,
)
from ab_review.note_editor import SegmentNoteEditor
from ab_review.partial_synth import PartialSynthEngine
from ab_review.retranscribe import retranscribe_pcm
from ab_review.state import ReviewState, build_review_segments
from ab_review.waveform_sync import compute_sync_metrics
from ab_review.yamnet_mask import analyze_review_context


def _load_wav_pcm(wav_path: Path, sr: int = 16000) -> np.ndarray:
    if not wav_path.is_file():
        return np.zeros(sr * 8, dtype=np.float32)
    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return arr


class ABReviewWindow:
    """파형 동기화 A/B 검수 독립 창 (단축키·레이아웃 독립)."""

    def __init__(
        self,
        parent: tk.Misc,
        wav_path: Path,
        notes: list[Any],
        *,
        on_notes_changed: Callable[[], None] | None = None,
        reviewed_sections: list[dict[str, Any]] | None = None,
        on_sections_changed: Callable[[list[dict[str, Any]]], None] | None = None,
        engine_mode: str = "lite",
        source_name: str = "",
    ) -> None:
        self.win = tk.Toplevel(parent)
        self.win.title("AutoScoreMaker — 파형 동기화 A/B 검수")
        self.win.geometry("1024x720")
        self.win.minsize(860, 580)
        self.win.configure(bg="#181A1F")

        self.sr = 16000
        self.orig_pcm = _load_wav_pcm(wav_path, self.sr)
        dur = self.orig_pcm.size / float(self.sr)
        ctx = analyze_review_context(wav_path)
        self.onset_w = float(ctx["onset_weight"])
        self.mask_ranges = list(ctx["mask_ranges"])

        self.synth = PartialSynthEngine(dur, self.sr, str(ctx["preset"]))
        self.synth.render_all(notes)
        self.editor = SegmentNoteEditor(notes)
        segs = build_review_segments(dur, notes)
        if reviewed_sections:
            saved = {str(d.get("seg_id", "")): d for d in reviewed_sections}
            for s in segs:
                if s.seg_id in saved:
                    s.verified = bool(saved[s.seg_id].get("verified", False))
                    s.edited_notes = int(saved[s.seg_id].get("edited_notes", 0))
        self.state = ReviewState(segs)
        self.on_notes_changed = on_notes_changed
        self.on_sections_changed = on_sections_changed
        self.engine_mode = engine_mode
        self.source_name = source_name or str(wav_path)

        self.selected_note: Any | None = None
        self.overlay_mode = False
        self.zoom_factor: float = 1.0
        self.chunk_label_var = tk.StringVar(value="8초")
        self._loop_after_id: str | None = None
        self._looping = False
        self._play_mode: str | None = None
        self._keys_down: set[str] = set()
        self._ph: int | None = None
        self._ph_job: str | None = None
        self._ph_wall: float = 0.0
        self._ph_t0: float = 0.0
        self._ph_t1: float = 1.0
        self._ph_dur: float = 0.0
        self._ph_start_off: float = 0.0
        self._seek_offset: float = 0.0
        self._cur_offset: float = 0.0
        self._ph_gap: float = 0.3
        self._ph_loop_mode: bool = False
        self._canvas_total_w: int = 400

        self._build_ui()
        self._bind_keys()
        self._refresh_all()
        self.win.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        top = tk.Frame(self.win, bg="#21252B", padx=8, pady=6)
        top.pack(side=tk.TOP, fill=tk.X)
        btns = [
            ("▶ 원음 (1 / F2)", self.play_orig, "#2563EB"),
            ("▶ MIDI (2 / F3)", self.play_midi, "#059669"),
            ("🔁 반복 비교 (R)", self.toggle_loop, "#D97706"),
            ("■ 정지 (Space)", self.stop_all, "#4B5563"),
            ("✓ 교정 완료", self.verify_current, "#10B981"),
            ("뷰 전환", self.toggle_view, "#374151"),
        ]
        for label, cmd, bg in btns:
            tk.Button(
                top, text=label, command=cmd, bg=bg, fg="#FFFFFF",
                relief="flat", padx=10, pady=4, font=("Malgun Gothic", 9),
            ).pack(side=tk.LEFT, padx=(0, 6))

        self.lbl_metric = tk.Label(
            top, text="유사도: --% | 오차: --ms", bg="#21252B", fg="#E5E7EB",
            font=("Malgun Gothic", 9, "bold"),
        )
        self.lbl_metric.pack(side=tk.RIGHT)

        hbar = ttk.Scrollbar(self.win, orient="horizontal")
        self.canvas = tk.Canvas(
            self.win, bg="#181A1F", height=300, highlightthickness=1,
            highlightbackground="#30363D", xscrollcommand=hbar.set,
        )
        hbar.configure(command=self.canvas.xview)
        self.canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=(6, 0))
        hbar.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(0, 4))
        self.canvas.bind("<Configure>", lambda _e: self._redraw_canvas())
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Double-Button-1>", self._on_canvas_double_click)

        edit_bar = tk.Frame(self.win, bg="#21252B", padx=8, pady=4)
        edit_bar.pack(side=tk.TOP, fill=tk.X)
        ed_btns = [
            ("◀ -20ms", lambda: self._nudge(-0.02, 0)),
            ("▶ +20ms", lambda: self._nudge(0.02, 0)),
            ("반음 ↑", lambda: self._nudge(0.0, 1)),
            ("반음 ↓", lambda: self._nudge(0.0, -1)),
            ("+ 음표 추가", self._add_note_at_center),
            ("- 삭제 (Del)", self._delete_selected_note),
            ("되돌리기", self._undo_note),
        ]
        for label, cmd in ed_btns:
            tk.Button(
                edit_bar, text=label, command=cmd, bg="#2D333B", fg="#F3F4F6",
                relief="flat", padx=8, pady=3,
            ).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            edit_bar, text="원음→MIDI (구간)", command=self.retranscribe_segment,
            bg="#0EA5E9", fg="#FFFFFF", relief="flat", padx=9, pady=3,
            font=("Malgun Gothic", 9, "bold"),
        ).pack(side=tk.LEFT, padx=(6, 6))

        self.btn_retrans_all = tk.Button(
            edit_bar, text="원음→MIDI (전체)", command=self.retranscribe_all,
            bg="#6366F1", fg="#FFFFFF", relief="flat", padx=9, pady=3,
            font=("Malgun Gothic", 9, "bold"),
        )
        self.btn_retrans_all.pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            edit_bar, text="줌 +", command=lambda: self._change_zoom(1.5),
            bg="#374151", fg="#F3F4F6", relief="flat", padx=7, pady=3,
        ).pack(side=tk.LEFT, padx=(4, 2))
        tk.Button(
            edit_bar, text="줌 -", command=lambda: self._change_zoom(1.0 / 1.5),
            bg="#374151", fg="#F3F4F6", relief="flat", padx=7, pady=3,
        ).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            edit_bar, text="◀ 이전", command=self.prev_segment,
            bg="#374151", fg="#F3F4F6", relief="flat", padx=7, pady=3,
        ).pack(side=tk.LEFT, padx=(0, 2))
        tk.Button(
            edit_bar, text="다음 ▶", command=self.next_segment,
            bg="#374151", fg="#F3F4F6", relief="flat", padx=7, pady=3,
        ).pack(side=tk.LEFT, padx=(0, 6))

        chunk_cb = ttk.Combobox(
            edit_bar,
            textvariable=self.chunk_label_var,
            values=["8초", "16초", "전체 곡"],
            state="readonly",
            width=7,
        )
        chunk_cb.pack(side=tk.LEFT, padx=(0, 6))
        chunk_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_chunk_changed())

        self.lbl_prog = tk.Label(
            edit_bar, text="0/0 완료", bg="#21252B", fg="#9CA3AF"
        )
        self.lbl_prog.pack(side=tk.RIGHT)

        self.listbox = tk.Listbox(
            self.win, height=7, bg="#21252B", fg="#E5E7EB",
            selectbackground="#2563EB", font=("Consolas", 10),
        )
        self.listbox.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(4, 8))
        self.listbox.bind("<<ListboxSelect>>", self._on_select_seg)

    def _bind_keys(self) -> None:
        self.win.bind("<KeyPress-1>", lambda _e: self._shortcut_play("1", self.play_orig))
        self.win.bind("<KeyRelease-1>", lambda _e: self._shortcut_release("1"))
        self.win.bind("<KeyPress-2>", lambda _e: self._shortcut_play("2", self.play_midi))
        self.win.bind("<KeyRelease-2>", lambda _e: self._shortcut_release("2"))
        self.win.bind("<KeyPress-F2>", lambda _e: self._shortcut_play("F2", self.play_orig))
        self.win.bind("<KeyRelease-F2>", lambda _e: self._shortcut_release("F2"))
        self.win.bind("<KeyPress-F3>", lambda _e: self._shortcut_play("F3", self.play_midi))
        self.win.bind("<KeyRelease-F3>", lambda _e: self._shortcut_release("F3"))
        self.win.bind("r", lambda _e: self.toggle_loop())
        self.win.bind("R", lambda _e: self.toggle_loop())
        self.win.bind("<space>", lambda _e: self.stop_all())
        self.win.bind("<Escape>", lambda _e: self.stop_all())
        self.win.bind("<Return>", lambda _e: self.verify_current())
        self.win.bind("<Left>", lambda e: self._key_nudge(e, -0.02, 0))
        self.win.bind("<Right>", lambda e: self._key_nudge(e, 0.02, 0))
        self.win.bind("<Up>", lambda e: self._key_nudge(e, 0.0, 1))
        self.win.bind("<Down>", lambda e: self._key_nudge(e, 0.0, -1))
        self.win.bind("<Control-Up>", lambda e: self._key_nudge(e, 0.0, 12, force=True))
        self.win.bind("<Control-Down>", lambda e: self._key_nudge(e, 0.0, -12, force=True))
        self.win.bind("<Control-z>", lambda _e: (self._undo_note(), "break")[1])
        self.win.bind("<Control-Z>", lambda _e: (self._undo_note(), "break")[1])
        self.win.bind("<Delete>", lambda _e: (self._delete_selected_note(), "break")[1])
        self.win.bind("<BackSpace>", lambda _e: (self._delete_selected_note(), "break")[1])
        self.win.bind("<Tab>", lambda _e: (self._select_next_note(1), "break")[1])
        self.win.bind("<Shift-Tab>", lambda _e: (self._select_next_note(-1), "break")[1])
        self.win.bind("<FocusOut>", lambda _e: self._keys_down.clear())
        self.canvas.focus_set()

    def _key_nudge(
        self,
        evt: tk.Event,
        dt_sec: float,
        d_midi: int,
        *,
        force: bool = False,
    ) -> str | None:
        if not force and getattr(evt, "widget", None) is self.listbox and d_midi != 0:
            return None
        self._nudge(dt_sec, d_midi)
        return "break"

    def _select_next_note(self, step: int = 1) -> None:
        _, _, t0, t1 = self._slice_buffers()
        notes = self.editor.notes_in_range(t0, t1)
        if not notes:
            return
        if self.selected_note in notes:
            idx = (notes.index(self.selected_note) + step) % len(notes)
        else:
            idx = 0
        self.selected_note = notes[idx]
        self._redraw_canvas()

    def _shortcut_play(self, key: str, fn: Callable[[], None]) -> str:
        if key not in self._keys_down:
            self._keys_down.add(key)
            fn()
        return "break"

    def _shortcut_release(self, key: str) -> None:
        self._keys_down.discard(key)

    def sync_notes(self, notes: list[Any]) -> None:
        """외부(피아노롤 등)에서 음표 목록이 변경되었을 때 동기화."""
        self.editor.notes = notes
        self.synth.render_all(notes)
        self._redraw_canvas()

    def _slice_buffers(self) -> tuple[np.ndarray, np.ndarray, float, float]:
        seg = self.state.current()
        if seg is None:
            return np.zeros(1), np.zeros(1), 0.0, 1.0
        i0 = max(0, int(seg.start * self.sr))
        i1 = min(self.orig_pcm.size, int(seg.end * self.sr))
        orig_s = self.orig_pcm[i0:i1]
        syn_s = self.synth.buffer[i0:i1]
        return orig_s, syn_s, seg.start, seg.end

    def _refresh_all(self) -> None:
        self.listbox.delete(0, tk.END)
        for s in self.state.segments:
            mark = "✓" if s.verified else "·"
            self.listbox.insert(
                tk.END, f"{mark} [{s.start:6.2f}s - {s.end:6.2f}s] {s.label}"
            )
        if self.state.segments:
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(self.state.current_idx)
        self.lbl_prog.configure(text=self.state.progress_text())
        self._redraw_canvas()

    def _redraw_canvas(self) -> None:
        orig_s, syn_s, t0, t1 = self._slice_buffers()
        notes = self.editor.notes_in_range(t0, t1)
        if self.selected_note not in notes:
            self.selected_note = notes[0] if notes else None
        ms, sim = compute_sync_metrics(
            orig_s, syn_s, sr=self.sr, onset_weight=self.onset_w
        )
        self.lbl_metric.configure(text=f"유사도: {sim:.1f}% | 오차: {ms:+.1f}ms")
        self._canvas_total_w = draw_dual_waveform(
            self.canvas, orig_s, syn_s, notes, t0, t1,
            self.selected_note, overlay=self.overlay_mode,
            mask_ranges=self.mask_ranges, zoom=self.zoom_factor,
        )
        if self._ph_job is not None:
            h = max(self.canvas.winfo_height(), 220)
            self._ph = self.canvas.create_line(
                0, 0, 0, h, fill="#EF4444", width=2, tags="playhead",
            )
            self._update_playhead_pos()
        else:
            self._draw_seek_cursor()

    def _on_select_seg(self, _evt: tk.Event) -> None:
        sel = self.listbox.curselection()
        if sel:
            self.stop_all()
            self.state.current_idx = sel[0]
            self._seek_offset = 0.0
            self._redraw_canvas()

    def _on_canvas_click(self, evt: tk.Event) -> None:
        self.canvas.focus_set()
        _, _, t0, t1 = self._slice_buffers()
        w = max(self._canvas_total_w, 1)
        cx = self.canvas.canvasx(evt.x)
        t_click = t0 + (cx / float(w)) * (t1 - t0)
        self._seek_offset = max(0.0, min(max(0.0, t1 - t0 - 0.05), t_click - t0))
        for n in self.editor.notes_in_range(t0, t1):
            if n.start <= t_click <= n.end:
                self.selected_note = n
                self._redraw_canvas()
                return
        self._draw_seek_cursor()

    def _estimate_midi_at(self, t_sec: float) -> int:
        """t_sec 주변 원음 파형에서 기본 음높이(MIDI) 추정."""
        i0 = max(0, int(round(t_sec * self.sr)))
        win = min(1024, self.orig_pcm.size - i0)
        if win >= 256:
            seg = self.orig_pcm[i0:i0 + win]
            if float(np.sqrt(np.mean(seg * seg))) >= 0.015:
                seg_c = seg - np.mean(seg)
                ac = np.correlate(seg_c, seg_c, mode="full")[win - 1:]
                min_lag = max(2, int(self.sr / 1100.0))
                max_lag = min(win // 2, int(self.sr / 65.0))
                if ac[0] > 1e-8 and max_lag > min_lag:
                    sub = ac[min_lag:max_lag]
                    idx = int(np.argmax(sub)) + min_lag
                    if ac[idx] / ac[0] >= 0.3:
                        freq = self.sr / float(idx)
                        return max(24, min(108, int(round(69 + 12 * np.log2(freq / 440.0)))))
        if self.selected_note is not None:
            return int(self.selected_note.midi)
        return 60

    def _on_canvas_double_click(self, evt: tk.Event) -> None:
        self.canvas.focus_set()
        _, _, t0, t1 = self._slice_buffers()
        w = max(self._canvas_total_w, 1)
        cx = self.canvas.canvasx(evt.x)
        t_click = round(t0 + (cx / float(w)) * (t1 - t0), 3)
        self._add_note_at(t_click)

    def _add_note_at_center(self) -> None:
        _, _, t0, t1 = self._slice_buffers()
        if self.selected_note is not None:
            t_pos = round(min(t1 - 0.1, self.selected_note.end + 0.05), 3)
        else:
            t_pos = round((t0 + t1) * 0.5, 3)
        self._add_note_at(t_pos)

    def _add_note_at(self, t_start: float) -> None:
        from models.note import Note, midi_to_name

        t_start = max(0.0, round(t_start, 3))
        midi = self._estimate_midi_at(t_start)
        note = Note(
            start=t_start,
            end=round(t_start + 0.25, 3),
            midi=midi,
            name=midi_to_name(midi),
            confidence=0.8,
        )
        dirty = self.editor.add_note(note)
        self.selected_note = note
        self.synth.update_region(self.editor.notes, dirty[0], dirty[1])
        cur = self.state.current()
        if cur:
            cur.edited_notes += 1
        if self.on_sections_changed:
            self.on_sections_changed([s.to_dict() for s in self.state.segments])
        if self.on_notes_changed:
            self.on_notes_changed()
        self._redraw_canvas()

    def _delete_selected_note(self) -> None:
        if self.selected_note is None:
            return
        dirty = self.editor.delete_note(self.selected_note)
        if dirty is None:
            return
        self.selected_note = None
        self.synth.update_region(self.editor.notes, dirty[0], dirty[1])
        cur = self.state.current()
        if cur:
            cur.edited_notes += 1
        if self.on_sections_changed:
            self.on_sections_changed([s.to_dict() for s in self.state.segments])
        if self.on_notes_changed:
            self.on_notes_changed()
        self._redraw_canvas()

    def _nudge(self, dt_sec: float, d_midi: int) -> None:
        if self.selected_note is None:
            return
        dirty = self.editor.move_note(self.selected_note, dt_sec, d_midi)
        self.synth.update_region(self.editor.notes, dirty[0], dirty[1])
        cur = self.state.current()
        if cur:
            cur.edited_notes += 1
        if self.on_sections_changed:
            self.on_sections_changed([s.to_dict() for s in self.state.segments])
        if self.on_notes_changed:
            self.on_notes_changed()
        self._redraw_canvas()

    def _undo_note(self) -> None:
        dirty = self.editor.undo()
        if dirty is None:
            return
        self.synth.update_region(self.editor.notes, dirty[0], dirty[1])
        if self.on_notes_changed:
            self.on_notes_changed()
        self._redraw_canvas()

    def retranscribe_segment(self) -> None:
        """현재 선택된 구간의 원음 파형에서 직접 MIDI 음표를 재추출해 교체."""
        self.stop_all()
        orig_s, _, t0, t1 = self._slice_buffers()
        if orig_s.size < 320:
            return
        try:
            new_notes = retranscribe_pcm(
                orig_s,
                sr=self.sr,
                offset_sec=t0,
                engine_mode=self.engine_mode,
                source_name=self.source_name,
            )
        except Exception as e:
            messagebox.showerror("재추출 오류", str(e), parent=self.win)
            return
        self.editor.replace_range(t0, t1, new_notes)
        self.synth.update_region(self.editor.notes, t0, t1)
        cur = self.state.current()
        if cur:
            cur.edited_notes += len(new_notes)
        if self.on_sections_changed:
            self.on_sections_changed([s.to_dict() for s in self.state.segments])
        if self.on_notes_changed:
            self.on_notes_changed()
        self._redraw_canvas()

    def retranscribe_all(self) -> None:
        """전체 원음 파형에서 직접 MIDI 음표를 재추출해 교체 (백그라운드)."""
        self.stop_all()
        if self.orig_pcm.size < 320:
            return
        self.btn_retrans_all.configure(state="disabled", text="재추출 중...")
        pcm_copy = self.orig_pcm.copy()

        def _worker() -> None:
            try:
                new_notes = retranscribe_pcm(
                    pcm_copy,
                    sr=self.sr,
                    offset_sec=0.0,
                    engine_mode=self.engine_mode,
                    source_name=self.source_name,
                )
                self.win.after(0, lambda: self._apply_retranscribe_all(new_notes))
            except Exception as exc:
                msg = str(exc)
                self.win.after(0, lambda: self._on_retranscribe_error(msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_retranscribe_all(self, new_notes: list[Any]) -> None:
        if not self.win.winfo_exists():
            return
        total_dur = self.orig_pcm.size / float(self.sr)
        self.editor.replace_range(0.0, total_dur + 1.0, new_notes)
        self.synth.render_all(self.editor.notes)
        self.btn_retrans_all.configure(state="normal", text="원음→MIDI (전체)")
        if self.on_notes_changed:
            self.on_notes_changed()
        self._redraw_canvas()

    def _on_retranscribe_error(self, msg: str) -> None:
        if not self.win.winfo_exists():
            return
        self.btn_retrans_all.configure(state="normal", text="원음→MIDI (전체)")
        messagebox.showerror("재추출 오류", msg, parent=self.win)

    def play_orig(self) -> None:
        if self._play_mode == "orig":
            self.stop_all()
            return
        self.stop_all()
        orig_s, _, t0, t1 = self._slice_buffers()
        seg_dur = orig_s.size / float(self.sr)
        if self._seek_offset >= max(0.0, seg_dur - 0.05):
            self._seek_offset = 0.0
        i0 = min(orig_s.size, max(0, int(round(self._seek_offset * self.sr))))
        sl = orig_s[i0:]
        if sl.size == 0:
            self._seek_offset = 0.0
            sl = orig_s
        self._play_mode = "orig"
        play_pcm_async(sl, self.sr)
        self._playhead_start(
            t0, t1, sl.size / float(self.sr), start_offset=self._seek_offset,
        )

    def play_midi(self) -> None:
        if self._play_mode == "midi":
            self.stop_all()
            return
        self.stop_all()
        _, syn_s, t0, t1 = self._slice_buffers()
        seg_dur = syn_s.size / float(self.sr)
        if self._seek_offset >= max(0.0, seg_dur - 0.05):
            self._seek_offset = 0.0
        i0 = min(syn_s.size, max(0, int(round(self._seek_offset * self.sr))))
        sl = syn_s[i0:]
        if sl.size == 0:
            self._seek_offset = 0.0
            sl = syn_s
        self._play_mode = "midi"
        play_pcm_async(sl, self.sr)
        self._playhead_start(
            t0, t1, sl.size / float(self.sr), start_offset=self._seek_offset,
        )

    def toggle_loop(self) -> None:
        if self._looping:
            self.stop_all()
            return
        self._looping = True
        self._schedule_loop_turn()

    def _schedule_loop_turn(self) -> None:
        if not self._looping:
            return
        orig_s, syn_s, t0, t1 = self._slice_buffers()
        gap_sec = 0.3
        buf = build_ab_loop_buffer(orig_s, syn_s, self.sr, gap_sec=gap_sec)
        play_pcm_async(buf, self.sr)
        seg_dur = orig_s.size / float(self.sr)
        self._playhead_start(t0, t1, seg_dur, loop_mode=True, gap_sec=gap_sec)
        wait_ms = max(300, int((buf.size / float(self.sr)) * 1000) + 60)
        self._loop_after_id = self.win.after(wait_ms, self._schedule_loop_turn)

    def _draw_seek_cursor(self) -> None:
        self.canvas.delete("seek_cursor")
        _, _, t0, t1 = self._slice_buffers()
        dur = max(t1 - t0, 0.01)
        frac = max(0.0, min(1.0, self._seek_offset / dur))
        x = frac * max(self._canvas_total_w, 1)
        h = max(self.canvas.winfo_height(), 220)
        self.canvas.create_line(
            x, 0, x, h, fill="#EF4444", width=2, tags="seek_cursor",
        )
        self._follow(x)

    def _playhead_start(
        self,
        t0: float,
        t1: float,
        dur: float,
        *,
        start_offset: float = 0.0,
        loop_mode: bool = False,
        gap_sec: float = 0.3,
    ) -> None:
        self._playhead_stop()
        self.canvas.delete("seek_cursor")
        if dur <= 0.0:
            return
        self._ph_t0 = t0
        self._ph_t1 = t1
        self._ph_dur = dur
        self._ph_start_off = start_offset
        self._cur_offset = start_offset
        self._ph_gap = gap_sec
        self._ph_loop_mode = loop_mode
        self._ph_wall = time.time()
        h = max(self.canvas.winfo_height(), 220)
        self._ph = self.canvas.create_line(
            0, 0, 0, h, fill="#EF4444", width=2, tags="playhead",
        )
        self._tick()

    def _playhead_stop(self) -> None:
        if self._ph_job is not None:
            self.win.after_cancel(self._ph_job)
            self._ph_job = None
        if self._ph is not None:
            self.canvas.delete(self._ph)
            self._ph = None
        self.canvas.delete("playhead")

    def _update_playhead_pos(self) -> bool:
        elapsed = time.time() - self._ph_wall
        seg_dur = max(self._ph_dur, 0.01)
        full_dur = max(self._ph_t1 - self._ph_t0, 0.01)
        if self._ph_loop_mode:
            total_loop = seg_dur * 2.0 + self._ph_gap * 2.0
            if elapsed >= total_loop:
                return False
            if elapsed <= seg_dur:
                frac = elapsed / seg_dur
            elif elapsed <= seg_dur + self._ph_gap:
                frac = 1.0
            elif elapsed <= seg_dur * 2.0 + self._ph_gap:
                frac = (elapsed - seg_dur - self._ph_gap) / seg_dur
            else:
                frac = 1.0
        else:
            if elapsed >= seg_dur:
                return False
            self._cur_offset = self._ph_start_off + elapsed
            frac = min(1.0, self._cur_offset / full_dur)

        x = max(0.0, min(1.0, frac)) * max(self._canvas_total_w, 1)
        h = max(self.canvas.winfo_height(), 220)
        if self._ph is not None:
            self.canvas.coords(self._ph, x, 0, x, h)
            self.canvas.tag_raise(self._ph)
        self._follow(x)
        return True

    def _tick(self) -> None:
        if not self._update_playhead_pos():
            self._ph_job = None
            if not self._looping:
                self._play_mode = None
                self._seek_offset = 0.0
                self._playhead_stop()
                self._draw_seek_cursor()
            return
        self._ph_job = self.win.after(40, self._tick)

    def _follow(self, x: float) -> None:
        """재생 커서가 화면 중앙에 오도록 따라 스크롤."""
        cw = max(1, self.canvas.winfo_width())
        total_w = max(1, self._canvas_total_w)
        if total_w > cw:
            frac = max(0.0, min(1.0, (x - cw * 0.5) / total_w))
            self.canvas.xview_moveto(frac)

    def verify_current(self) -> None:
        self.stop_all()
        self.state.mark_verified()
        if self.on_sections_changed:
            self.on_sections_changed([s.to_dict() for s in self.state.segments])
        self._refresh_all()

    def toggle_view(self) -> None:
        self.overlay_mode = not self.overlay_mode
        self._redraw_canvas()

    def _change_zoom(self, factor: float) -> None:
        self.zoom_factor = max(1.0, min(8.0, self.zoom_factor * factor))
        if self.zoom_factor <= 1.01:
            self.zoom_factor = 1.0
        self._redraw_canvas()
        if self.zoom_factor == 1.0:
            self.canvas.xview_moveto(0.0)

    def prev_segment(self) -> None:
        if not self.state.segments:
            return
        self.stop_all()
        self.state.current_idx = max(0, self.state.current_idx - 1)
        self._seek_offset = 0.0
        self._refresh_all()

    def next_segment(self) -> None:
        if not self.state.segments:
            return
        self.stop_all()
        self.state.current_idx = min(
            len(self.state.segments) - 1, self.state.current_idx + 1
        )
        self._seek_offset = 0.0
        self._refresh_all()

    def _on_chunk_changed(self) -> None:
        self.stop_all()
        dur = self.orig_pcm.size / float(self.sr)
        choice = self.chunk_label_var.get()
        if choice == "16초":
            chunk_sec = 16.0
        elif choice == "전체 곡":
            chunk_sec = max(dur, 1.0)
        else:
            chunk_sec = 8.0
        segs = build_review_segments(dur, self.editor.notes, chunk_sec=chunk_sec)
        self.state = ReviewState(segs)
        self._seek_offset = 0.0
        self._refresh_all()

    def stop_all(self) -> None:
        if self._ph_job is not None and not self._ph_loop_mode:
            self._seek_offset = self._cur_offset
        self._looping = False
        self._play_mode = None
        if self._loop_after_id is not None:
            self.win.after_cancel(self._loop_after_id)
            self._loop_after_id = None
        self._playhead_stop()
        self._draw_seek_cursor()
        stop_audio()

    def _on_close(self) -> None:
        self.stop_all()
        self.win.destroy()
