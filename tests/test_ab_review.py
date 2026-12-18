# encoding: utf-8
"""AutoScoreMaker/ab_review 모듈 단위 테스트."""
from __future__ import annotations

import sys
import tempfile
import tkinter as tk
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ab_review.master_mixer import apply_fade, build_ab_loop_buffer
from ab_review.note_editor import SegmentNoteEditor
from ab_review.panel import ABReviewWindow
from ab_review.partial_synth import PartialSynthEngine
from ab_review.retranscribe import retranscribe_pcm
from ab_review.state import ReviewState, build_review_segments
from ab_review.waveform_sync import compute_sync_metrics
from models.note import Note


def _write_test_wav(path: Path, sec: float = 3.0) -> None:
    sr = 16000
    t = np.linspace(0.0, sec, int(sr * sec), endpoint=False)
    sig = (0.25 * np.sin(2.0 * np.pi * 440.0 * t) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(sig.tobytes())


class TestABReview(unittest.TestCase):
    """Dirty Region, Spectral Flux 교차상관, 편집/Undo, 독립 창 검증."""

    def test_partial_synth_and_note_editor(self) -> None:
        notes = [Note(0.5, 1.0, 69, "A4", 0.9), Note(2.0, 2.5, 72, "C5", 0.8)]
        eng = PartialSynthEngine(3.0, 16000, preset="piano")
        eng.render_all(notes)
        ed = SegmentNoteEditor(notes)
        dirty = ed.move_note(notes[0], dt_sec=0.1, d_midi=2)
        self.assertAlmostEqual(notes[0].start, 0.6, places=2)
        self.assertEqual(notes[0].midi, 71)
        rng = eng.update_region(notes, dirty[0], dirty[1])
        self.assertLess(rng[0], 0.6)
        self.assertGreater(rng[1], 1.1)

        undone = ed.undo()
        self.assertIsNotNone(undone)
        self.assertAlmostEqual(notes[0].start, 0.5, places=2)
        self.assertEqual(notes[0].midi, 69)

    def test_sync_metrics_and_crossfade(self) -> None:
        sr = 16000
        eng = PartialSynthEngine(2.0, sr, preset="piano")
        notes = [Note(0.2, 0.7, 69, "A4", 0.9), Note(1.0, 1.5, 72, "C5", 0.9)]
        buf = eng.render_all(notes)
        ms, sim = compute_sync_metrics(buf, buf, sr=sr)
        self.assertAlmostEqual(ms, 0.0, places=1)
        self.assertGreater(sim, 95.0)

        faded = apply_fade(np.ones(800, dtype=np.float32), sr=sr, fade_ms=8.0)
        self.assertAlmostEqual(float(faded[0]), 0.0, places=3)
        loop = build_ab_loop_buffer(buf[:8000], buf[:8000], sr=sr, gap_sec=0.3)
        self.assertGreater(loop.size, 16000)

    def test_state_and_window_smoke(self) -> None:
        notes = [Note(0.2, 1.0, 69, "A4", 0.4)]
        segs = build_review_segments(4.0, notes, chunk_sec=2.0)
        st = ReviewState(segs)
        self.assertEqual(len(segs), 2)
        nxt = st.mark_verified()
        self.assertEqual(nxt, 1)
        self.assertEqual(st.progress_text(), "1/2 완료")

        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "analysis.wav"
            _write_test_wav(wav, 2.0)
            root = tk.Tk()
            root.withdraw()
            saved_sections: list[dict] = []
            win = ABReviewWindow(
                root, wav, notes,
                on_sections_changed=lambda secs: (
                    saved_sections.clear(), saved_sections.extend(secs)
                ),
            )
            win._nudge(0.02, 1)
            win.toggle_view()
            win.verify_current()
            self.assertTrue(saved_sections and saved_sections[0]["verified"])
            win.sync_notes(notes)
            win._on_close()

            win2 = ABReviewWindow(root, wav, notes, reviewed_sections=saved_sections)
            self.assertTrue(win2.state.segments[0].verified)
            self.assertTrue(bool(win2.win.bind("<KeyPress-F2>")))
            self.assertTrue(bool(win2.win.bind("<KeyPress-F3>")))
            win2._shortcut_play("F2", win2.play_orig)
            self.assertEqual(win2._play_mode, "orig")
            win2._shortcut_play("F2", win2.play_orig)  # key-repeat ignored while held
            self.assertEqual(win2._play_mode, "orig")
            win2._shortcut_release("F2")
            win2._shortcut_play("F2", win2.play_orig)  # second press toggles off
            self.assertIsNone(win2._play_mode)
            self.assertTrue(bool(win2.win.bind("<Left>")))
            self.assertTrue(bool(win2.win.bind("<Right>")))
            self.assertTrue(bool(win2.win.bind("<Up>")))
            self.assertTrue(bool(win2.win.bind("<Down>")))
            self.assertTrue(bool(win2.win.bind("<Tab>")))
            win2._select_next_note(1)
            win2._add_note_at(0.5)
            self.assertEqual(len(win2.editor.notes), 2)
            win2._delete_selected_note()
            self.assertEqual(len(win2.editor.notes), 1)
            win2._undo_note()
            self.assertEqual(len(win2.editor.notes), 2)
            win2._undo_note()
            self.assertEqual(len(win2.editor.notes), 1)
            win2._playhead_start(0.0, 2.0, 2.0)
            self.assertIsNotNone(win2._ph)
            win2._redraw_canvas()
            self.assertIsNotNone(win2._ph)
            self.assertTrue(bool(win2.canvas.find_withtag("playhead")))
            win2._cur_offset = 0.85
            win2.stop_all()
            self.assertIsNone(win2._ph)
            self.assertAlmostEqual(win2._seek_offset, 0.85, places=2)
            self.assertTrue(bool(win2.canvas.find_withtag("seek_cursor")))
            win2._shortcut_play("F3", win2.play_midi)
            self.assertAlmostEqual(win2._ph_start_off, 0.85, places=2)
            win2.stop_all()
            win2._change_zoom(1.5)
            self.assertGreater(win2.zoom_factor, 1.0)
            win2._change_zoom(0.1)
            self.assertEqual(win2.zoom_factor, 1.0)
            win2.chunk_label_var.set("전체 곡")
            win2._on_chunk_changed()
            self.assertEqual(len(win2.state.segments), 1)
            win2.retranscribe_segment()
            self.assertGreaterEqual(len(win2.editor.notes), 1)
            win2._undo_note()
            self.assertEqual(len(win2.editor.notes), 1)
            win2._on_close()
            root.destroy()

    def test_retranscribe_pcm_and_replace_range(self) -> None:
        sr = 16000
        t = np.linspace(0.0, 1.0, sr, endpoint=False)
        pcm = (0.3 * np.sin(2.0 * np.pi * 440.0 * t)).astype(np.float32)
        extracted = retranscribe_pcm(pcm, sr=sr, offset_sec=2.0)
        self.assertTrue(extracted)
        self.assertGreaterEqual(extracted[0].start, 2.0)
        self.assertEqual(extracted[0].midi, 69)

        orig = [Note(0.1, 0.5, 60, "C4", 0.8), Note(2.1, 2.8, 62, "D4", 0.8)]
        ed = SegmentNoteEditor(orig)
        ed.replace_range(2.0, 3.0, extracted)
        self.assertTrue(any(n.midi == 69 for n in ed.notes))
        ed.undo()
        self.assertEqual([n.midi for n in ed.notes], [60, 62])

    def test_ai_transcriber_routing_and_fallback(self) -> None:
        from unittest.mock import patch
        from core import ai_transcriber

        self.assertEqual(ai_transcriber.detect_instrument("song_피아노.wav"), "piano")
        self.assertEqual(ai_transcriber.detect_instrument("song_기타.wav"), "guitar")
        self.assertEqual(ai_transcriber.detect_instrument("song_음성.wav"), "vocal")
        self.assertEqual(ai_transcriber.detect_instrument("song_베이스.wav"), "bass")
        self.assertEqual(ai_transcriber.detect_instrument("song_드럼.wav"), "drum")

        with patch.object(
            ai_transcriber, "available_gpus", return_value=["cuda:0", "cuda:1", "cuda:2"]
        ):
            self.assertEqual(ai_transcriber.pick_device(0), "cuda:0")
            self.assertEqual(ai_transcriber.pick_device(1), "cuda:1")
            self.assertEqual(ai_transcriber.pick_device(2), "cuda:2")
            self.assertEqual(ai_transcriber.pick_device(3), "cuda:0")

        notes, msg = ai_transcriber.transcribe_ai("dummy.wav", "song_드럼.wav")
        self.assertIsNone(notes)
        self.assertIn("Rust", msg)

    def test_main_window_open_ab_review(self) -> None:
        from models.project import Project
        from ui.main_window import MainWindow

        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "analysis.wav"
            _write_test_wav(wav, 2.0)
            prj = Project(
                source="test.wav",
                work_dir=tmp,
                notes=[Note(0.2, 0.8, 69, "A4", 0.9)],
            )
            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root)
            app._on_done(prj)
            app.open_ab_review()
            self.assertIsNotNone(app._ab_win)
            self.assertTrue(app._ab_win.win.winfo_exists())
            app._ab_win._nudge(0.02, 1)
            app._ab_win._on_close()
            root.destroy()


if __name__ == "__main__":
    unittest.main()
