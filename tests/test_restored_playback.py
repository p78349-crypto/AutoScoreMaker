import queue
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import soundfile as sf

from core import engine_runner
from models.note import Note
from multitrack.session import Track
from playback import player
from ui.ensemble_panel import EnsemblePanel
from ui.main_window import MainWindow


class RestoredPlaybackTests(unittest.TestCase):
    def make_window(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        root.withdraw()
        self.addCleanup(root.destroy)
        return root, MainWindow(root)

    def test_existing_buttons_and_space_bindings(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        root.withdraw()
        try:
            window = MainWindow(root)
            self.assertNotIn("PlaybackShortcuts", window.roll.view.canvas.bindtags())
            self.assertIn("_play_original", window.roll.view.canvas.bind("<space>"))
            self.assertTrue(window.staff.canvas.bind("<space>"))
            self.assertIn("_space_playback", window.ensemble.canvas.bind("<space>"))
            self.assertIn("_space_release", window.ensemble.canvas.bind("<KeyRelease-space>"))
            self.assertFalse(window.ensemble.canvas.bind("<KeyPress>"))
            self.assertFalse(window.ensemble.canvas.bind("<KeyRelease>"))
            self.assertFalse(root.bind("<ButtonPress>"))
            self.assertFalse(root.bind("<MouseWheel>"))
            self.assertEqual(window.ensemble.btn_play._command, window.ensemble.play_all)
            self.assertEqual(window.ensemble.btn_audio._command, window.ensemble.play_audio_all)
            self.assertEqual(window.ensemble.btn_stop._command, window.ensemble.stop)
            note = Note(1, 2, 60, "C4", 1.0)
            window.roll.ctrl.sel = [note]
            window.roll.ctrl.audio_path = "audio.wav"
            with patch("pianoroll.controller.player.play_segment") as play:
                window.roll.ctrl._play_original()
                play.assert_called_once_with("audio.wav", 1, 2)

            window.ensemble._tracks = [Track("piano", "melodic", ".", [note])]
            with patch("ui.ensemble_panel.player.play_mix", return_value=1) as play, patch(
                "ui.ensemble_panel.player.stop"
            ) as stop:
                window.ensemble.btn_play._on_click()
                play.assert_called_once()
                window.ensemble.btn_stop._on_click()
                stop.assert_called_once()
        finally:
            root.destroy()

    def test_repeated_ensemble_play_leaves_no_timer_after_stop(self):
        root, window = self.make_window()
        panel = window.ensemble
        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        with patch("ui.ensemble_panel.player.play_mix", return_value=10), patch(
            "ui.ensemble_panel.player.stop"
        ):
            panel.play_all()
            first = panel._ph_job
            panel.play_all()
            second = panel._ph_job
            panel.stop()
            root.after(100, root.quit)
            root.mainloop()
        jobs = root.tk.splitlist(root.tk.call("after", "info"))
        self.assertNotIn(first, jobs)
        self.assertNotIn(second, jobs)
        self.assertIsNone(panel._ph_job)

    def test_ensemble_space_toggles_midi_once_per_press(self):
        root, window = self.make_window()
        panel = window.ensemble
        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        event = SimpleNamespace(state=0)
        with patch.object(panel.canvas, "winfo_ismapped", return_value=True), patch(
            "ui.ensemble_panel.player.play_mix", return_value=10
        ) as play, patch("ui.ensemble_panel.player.stop") as stop:
            self.assertEqual(panel._space_playback(event), "break")
            self.assertEqual(panel._space_playback(event), "break")
            play.assert_called_once()
            stop.assert_not_called()
            panel._space_release(event)
            self.assertEqual(panel._space_playback(event), "break")
            stop.assert_called_once()
            self.assertIsNone(panel._ph_job)
            panel._space_release(event)
            panel._space_playback(event)
            self.assertEqual(play.call_count, 2)
            panel.stop()

    def test_ensemble_space_ignores_audio_and_modified_or_hidden_events(self):
        root, window = self.make_window()
        panel = window.ensemble
        event = SimpleNamespace(state=0)
        with patch.object(panel, "play_all") as play, patch.object(panel, "stop") as stop:
            self.assertIsNone(panel._space_playback(event))
            with patch.object(panel.canvas, "winfo_ismapped", return_value=True):
                for modifiers in (1, 4, 0x20000):
                    with patch("ui.ensemble_panel.sys.platform", "win32"):
                        self.assertIsNone(panel._space_playback(SimpleNamespace(state=modifiers)))
                panel._play_mode = "audio"
                self.assertEqual(panel._space_playback(event), "break")
                panel._space_release(event)
            play.assert_not_called()
            stop.assert_not_called()

    def test_ensemble_canvas_click_gives_keyboard_focus(self):
        root, window = self.make_window()
        with patch.object(window.ensemble.canvas, "focus_set") as focus:
            window.ensemble._on_canvas_click(SimpleNamespace(x=10, y=10))
        focus.assert_called_once_with()

    def test_muting_during_midi_and_audio_keeps_position(self):
        for mode in ("midi", "audio"):
            with self.subTest(mode=mode):
                root, window = self.make_window()
                panel = window.ensemble
                note = Note(0, 20, 60, "C4", 1.0)
                first = Track("first", "melodic", "one", [note])
                second = Track("second", "melodic", "two", [note])
                panel._tracks = [first, second]
                clock = [100.0]
                target = "play_mix" if mode == "midi" else "play_audio_mix"
                with patch("ui.ensemble_panel.time.monotonic", side_effect=lambda: clock[0]), patch(
                    f"ui.ensemble_panel.player.{target}", return_value=20
                ) as play, patch("ui.ensemble_panel.player.stop"):
                    panel._start_playback(mode, 0.0, 1.0)
                    clock[0] = 102.0
                    panel._toggle_mute(first)
                    self.assertAlmostEqual(play.call_args.args[1], 2.0)
                    self.assertEqual(len(play.call_args.args[0]), 1)
                    panel._toggle_mute(second)
                    self.assertEqual(play.call_count, 2)
                    self.assertEqual(panel._play_mode, mode)
                    clock[0] = 103.0
                    panel._toggle_mute(first)
                    self.assertAlmostEqual(play.call_args.args[1], 3.0)
                    self.assertEqual(len(play.call_args.args[0]), 1)
                    panel.stop()

    def test_note_preview_stops_ensemble_and_its_timer_first(self):
        root, window = self.make_window()
        panel = window.ensemble
        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        calls = []
        with patch("ui.ensemble_panel.player.play_mix", return_value=10), patch(
            "ui.ensemble_panel.player.stop", side_effect=lambda: calls.append("stop")
        ), patch("ui.ensemble_panel.player.play_tone", side_effect=lambda *a: calls.append("tone")):
            panel.play_all()
            x, y = panel.canvas.canvasx(10), panel.canvas.canvasy(10)
            panel._note_hits = [(note, x - 2, y - 2, x + 2, y + 2)]
            panel._on_canvas_click(SimpleNamespace(x=10, y=10))
        self.assertEqual(calls, ["stop", "tone"])
        self.assertIsNone(panel._ph_job)
        self.assertIsNone(panel._play_mode)

    def test_audio_mute_rebuilds_real_mix_from_current_position(self):
        root, window = self.make_window()
        panel = window.ensemble
        clock = [100.0]
        with tempfile.TemporaryDirectory() as folder:
            dirs = [Path(folder) / "one", Path(folder) / "two"]
            for directory, amplitude in zip(dirs, (0.1, 0.2)):
                directory.mkdir()
                sf.write(
                    str(directory / "analysis.wav"),
                    np.full(22050 * 3, amplitude, dtype="float32"), 22050,
                )
            panel._tracks = [Track(str(d), "melodic", str(d), []) for d in dirs]
            with patch("ui.ensemble_panel.time.monotonic", side_effect=lambda: clock[0]), patch(
                "playback.player._play_array"
            ) as output, patch("ui.ensemble_panel.player.stop"):
                panel.play_audio_all()
                self.assertEqual(len(output.call_args.args[0]), 22050 * 3)
                clock[0] = 101.0
                panel._toggle_mute(panel._tracks[0])
                samples = output.call_args.args[0]
                self.assertEqual(len(samples), 22050 * 2)
                self.assertAlmostEqual(float(np.mean(samples)), 0.2, places=3)
                panel.stop()

    def test_ensemble_root_space_works_without_canvas_click_and_skips_inputs(self):
        root, window = self.make_window()
        panel = window.ensemble
        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        with patch.object(panel.canvas, "focus_set") as focus:
            window._switch_section("ensemble")
            focus.assert_called_once_with()
        with patch.object(panel.canvas, "winfo_ismapped", return_value=True), patch(
            "ui.ensemble_panel.player.play_mix", return_value=10
        ) as play, patch("ui.ensemble_panel.player.stop") as stop:
            ev_btn = SimpleNamespace(widget=panel.btn_play, state=0)
            self.assertEqual(panel._root_space_playback(ev_btn), "break")
            play.assert_called_once()
            panel._root_space_release(ev_btn)
            self.assertEqual(panel._root_space_playback(ev_btn), "break")
            stop.assert_called_once()
            panel._root_space_release(ev_btn)
            for ignored in (panel.bpm_spin, panel.speed_combo, tk.Entry(root), ttk.Button(root)):
                self.assertIsNone(panel._root_space_playback(SimpleNamespace(widget=ignored, state=0)))
            self.assertEqual(play.call_count, 1)
        with patch.object(panel.canvas, "winfo_ismapped", return_value=False):
            self.assertIsNone(panel._root_space_playback(SimpleNamespace(widget=panel.ctrl_frame, state=0)))

    def test_ensemble_f8_toggles_audio_and_respects_visibility_and_modifiers(self):
        root, window = self.make_window()
        panel = window.ensemble
        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        ev = SimpleNamespace(widget=panel.btn_audio, state=0)
        with patch.object(panel.canvas, "winfo_ismapped", return_value=False), patch(
            "ui.ensemble_panel.player.play_audio_mix"
        ) as play:
            self.assertIsNone(panel._root_audio_shortcut_playback(ev))
            play.assert_not_called()
        with patch.object(panel.canvas, "winfo_ismapped", return_value=True), patch(
            "ui.ensemble_panel.player.play_audio_mix", return_value=10
        ) as play, patch("ui.ensemble_panel.player.stop") as stop:
            self.assertEqual(panel._root_audio_shortcut_playback(ev), "break")
            self.assertEqual(panel._root_audio_shortcut_playback(ev), "break")
            play.assert_called_once()
            panel._root_audio_shortcut_release(ev)
            panel._play_mode = "audio"
            self.assertEqual(panel._root_audio_shortcut_playback(ev), "break")
            stop.assert_called_once()
            panel._root_audio_shortcut_release(ev)
            for modifiers in (1, 4, 0x20000):
                with patch("ui.ensemble_panel.sys.platform", "win32"):
                    self.assertIsNone(
                        panel._root_audio_shortcut_playback(SimpleNamespace(widget=panel.btn_audio, state=modifiers))
                    )
            self.assertEqual(play.call_count, 1)

    def test_roll_and_staff_left_right_move_selected_notes_by_sixteenth(self):
        root, window = self.make_window()
        note = Note(0.5, 1.0, 60, "C4", 1.0)
        window.roll.set_notes([note])
        window.roll.view.grid_bpm = 120.0
        window.roll.ctrl.sel = [note]
        self.assertTrue(window.roll.view.canvas.bind("<Left>"))
        self.assertTrue(window.roll.view.canvas.bind("<Right>"))
        self.assertTrue(window.staff.canvas.bind("<Left>"))
        self.assertTrue(window.staff.canvas.bind("<Right>"))

        # BPM 120 -> 1/16박자 = 0.125초
        self.assertEqual(window.roll.ctrl._move_x(1), "break")
        self.assertAlmostEqual(note.start, 0.625)
        self.assertAlmostEqual(note.end, 1.125)
        self.assertEqual(window.roll.ctrl._move_x(-1), "break")
        self.assertAlmostEqual(note.start, 0.5)
        self.assertAlmostEqual(note.end, 1.0)

        # Ctrl+Z로 되돌리기 가능
        window.roll.ctrl._undo(None)
        self.assertAlmostEqual(window.roll.get_notes()[0].start, 0.625)

        # 0초에서 왼쪽 이동 시 불필요한 undo 스냅샷을 남기지 않음
        edge = Note(0.0, 0.5, 60, "C4", 1.0)
        window.roll.set_notes([edge])
        window.roll.ctrl.sel = [edge]
        self.assertEqual(window.roll.ctrl._move_x(-1), "break")
        self.assertAlmostEqual(edge.start, 0.0)
        self.assertFalse(window.roll.editor.undo())

        # 오선보 상하 이동·삭제·취소 바인딩 및 탭 전환 시 자동 초점 확인
        for seq in ("<Up>", "<Down>", "<Control-Up>", "<Control-Down>", "<Delete>", "<Control-z>"):
            self.assertTrue(window.staff.canvas.bind(seq))
        self.assertEqual(window.roll.ctrl._semi(1), "break")
        self.assertEqual(edge.midi, 61)
        window.notebook.select(window.roll)
        with patch.object(window.roll.view.canvas, "focus_set") as roll_focus:
            window._on_tab_changed()
            roll_focus.assert_called_once_with()
        window.notebook.select(window.staff)
        with patch.object(window.staff.canvas, "focus_set") as staff_focus:
            window._on_tab_changed()
            staff_focus.assert_called_once_with()

    def test_roll_f4_f5_and_staff_f6_f7_toggle_melody_and_source(self):
        root, window = self.make_window()
        note = Note(0.5, 2.5, 60, "C4", 1.0)
        window.roll.set_notes([note])
        window.roll.set_audio("audio.wav")

        # 피아노롤 F4(멜로디), F5(원본)
        ev_roll = SimpleNamespace(widget=window.roll.view.canvas, state=0)
        with patch.object(window.roll.view.canvas, "winfo_ismapped", return_value=False), patch(
            "pianoroll.panel.player.play_melody"
        ) as play:
            self.assertIsNone(window.roll._root_shortcut_play("melody", ev_roll))
            play.assert_not_called()
        with patch.object(window.roll.view.canvas, "winfo_ismapped", return_value=True), patch(
            "pianoroll.panel.player.play_melody", return_value=2.0
        ) as play_m, patch("pianoroll.panel.player.play_segment") as play_s, patch(
            "pianoroll.panel.player.stop"
        ) as stop:
            self.assertEqual(window.roll._root_shortcut_play("melody", ev_roll), "break")
            self.assertEqual(window.roll._root_shortcut_play("melody", ev_roll), "break")
            play_m.assert_called_once_with([note], 0.0, metronome=None)
            window.roll._root_shortcut_release("F4")
            self.assertEqual(window.roll._root_shortcut_play("source", ev_roll), "break")
            stop.assert_called_once()
            play_s.assert_called_once_with("audio.wav", 0.0, 2.5, pad=0.0, metronome=None)
            window.roll._root_shortcut_release("F5")
            self.assertEqual(window.roll._root_shortcut_play("source", ev_roll), "break")
            self.assertEqual(stop.call_count, 2)
            self.assertIsNone(window.roll._ph_job)

        # 오선보 F6(멜로디), F7(원본)
        ev_staff = SimpleNamespace(widget=window.staff.canvas, state=0)
        with patch.object(window.staff.canvas, "winfo_ismapped", return_value=False), patch(
            "staffview.panel.player.play_melody"
        ) as play:
            self.assertIsNone(window.staff._root_shortcut_play("melody", ev_staff))
            play.assert_not_called()
        with patch.object(window.staff.canvas, "winfo_ismapped", return_value=True), patch(
            "staffview.panel.player.play_melody", return_value=2.0
        ) as play_m, patch("staffview.panel.player.play_segment") as play_s, patch(
            "staffview.panel.player.stop"
        ) as stop:
            self.assertEqual(window.staff._root_shortcut_play("melody", ev_staff), "break")
            play_m.assert_called_once()
            window.staff._root_shortcut_release("F6")
            self.assertEqual(window.staff._root_shortcut_play("melody", ev_staff), "break")
            stop.assert_called_once()
            window.staff._root_shortcut_release("F6")
            self.assertEqual(window.staff._root_shortcut_play("source", ev_staff), "break")
            play_s.assert_called_once()
            window.staff._root_shortcut_release("F7")
            self.assertEqual(window.staff._root_shortcut_play("source", ev_staff), "break")
            self.assertEqual(stop.call_count, 2)
            self.assertIsNone(window.staff._ph_job)

    def test_roll_and_staff_follow_centers_playhead(self):
        root, window = self.make_window()
        for panel, canvas in (
            (window.staff, window.staff.canvas),
            (window.roll, window.roll.view.canvas),
        ):
            with patch.object(canvas, "winfo_width", return_value=400), patch.object(
                canvas, "cget", return_value="0 0 2000 240"
            ), patch.object(canvas, "xview_moveto") as move:
                panel._follow(1000.0)
                move.assert_called_once()
                self.assertAlmostEqual(move.call_args.args[0], (1000.0 - 200.0) / 2000.0)

    def test_meter_parsing_manual_input_and_metronome_synthesis(self):
        self.assertEqual(player.parse_meter("7/8"), (7, 8))
        self.assertEqual(player.parse_meter(" 11 / 16 "), (11, 16))
        for invalid in ("abc", "0/4", "4/3", "33/4", "4/4/4"):
            with self.assertRaises(ValueError):
                player.parse_meter(invalid)

        # BPM 120, 6/8박자 -> 1박 = 0.25초 (0s 강박, 0.25s 약박, 0.75s 중강박)
        sr = 22050
        buf = np.zeros(sr * 2, dtype="float32")
        player.render_metronome(buf, sr, t0=0.0, speed=1.0, bpm=120.0, meter="6/8", gain=0.5)
        self.assertGreater(float(np.max(np.abs(buf[:1000]))), 0.1)
        self.assertGreater(float(np.max(np.abs(buf[int(0.25 * sr):int(0.25 * sr) + 1000]))), 0.05)

        root, window = self.make_window()
        panel = window.ensemble
        panel.meter_var.set("11/8")
        panel._on_meter_changed()
        self.assertEqual(panel._meter, "11/8")
        panel.meter_var.set("bad")
        panel._on_meter_changed()
        self.assertEqual(panel._meter, "11/8")
        self.assertEqual(panel.meter_var.get(), "11/8")

        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        with patch("ui.ensemble_panel.player.play_mix", return_value=10) as play, patch(
            "ui.ensemble_panel.player.stop"
        ):
            panel.play_all()
            self.assertIsNone(play.call_args.kwargs.get("metronome"))
            panel._toggle_metronome()
            self.assertEqual(play.call_args.kwargs.get("metronome"), (120.0, "11/8"))
            panel.stop()

    def test_roll_and_staff_meter_and_metronome_sync(self):
        root, window = self.make_window()
        note = Note(0.0, 2.0, 60, "C4", 1.0)
        window.roll.set_notes([note])
        window.roll.view.set_grid(120.0, 0.25)
        window.roll.set_audio("audio.wav")

        window.roll.meter_var.set("7/8")
        window.roll._on_meter_changed()
        window.notebook.select(window.staff)
        window._on_tab_changed()
        self.assertEqual(window.roll.view.grid_meter, "7/8")
        self.assertEqual(window.staff.meter_var.get(), "7/8")

        window.staff.meter_var.set("bad")
        window.staff._on_meter_changed()
        self.assertEqual(window.staff.meter_var.get(), "7/8")

        window.roll._metro_var.set(True)
        with patch("pianoroll.panel.player.play_melody", return_value=2.0) as play_m, patch(
            "pianoroll.panel.player.stop"
        ):
            window.roll._play_melody()
            self.assertEqual(play_m.call_args.kwargs.get("metronome"), (120.0, "7/8", 0.25))
            window.roll._stop()

        window.staff._metro_var.set(True)
        with patch("staffview.panel.player.play_segment") as play_s, patch(
            "staffview.panel.player.stop"
        ):
            window.staff._play_source()
            self.assertEqual(play_s.call_args.kwargs.get("metronome"), (120.0, "7/8", 0.25))
            window.staff._stop()

    def test_save_musicxml_supports_html_and_view_score_choices(self):
        from musicxml.builder import export_musicxml
        from musicxml.ui_hook import _clean_title, _infer_part_name, save_musicxml, view_score

        note = Note(0.0, 1.0, 60, "C4", 1.0)
        self.assertLessEqual(len(_clean_title("A" * 90 + "_track_3")), 72)
        self.assertEqual(_infer_part_name(SimpleNamespace(), "song_기타_track_1.wav"), "Guitar")
        self.assertEqual(_infer_part_name(SimpleNamespace(), "song_기타음_track_2.wav"), "Synth")
        with tempfile.TemporaryDirectory() as folder:
            xml_land = Path(folder) / "land.musicxml"
            export_musicxml([note], str(xml_land), title="B" * 90, landscape=True, part_name="Guitar")
            xml_text = xml_land.read_text(encoding="utf-8")
            self.assertIn("<millimeters>7.05556</millimeters>", xml_text)
            self.assertIn("<page-width>1683.78</page-width>", xml_text)
            self.assertIn("<part-name>Guitar</part-name>", xml_text)
            self.assertIn("…" , xml_text)

            xml_8vb = Path(folder) / "low_8vb.musicxml"
            export_musicxml([Note(0.0, 1.0, 45, "A2", 1.0)], str(xml_8vb))
            self.assertIn("<clef-octave-change>-1</clef-octave-change>", xml_8vb.read_text(encoding="utf-8"))

            xml_bass = Path(folder) / "bass.musicxml"
            export_musicxml([Note(0.0, 1.0, 38, "D2", 1.0)], str(xml_bass))
            self.assertIn("<sign>F</sign>", xml_bass.read_text(encoding="utf-8"))

            out_html = Path(folder) / "score.html"
            win = SimpleNamespace(
                project=SimpleNamespace(
                    source="song.wav", work_dir=folder, bpm=120.0, beat_offset=0.0, notes=[note],
                ),
                roll=SimpleNamespace(view=SimpleNamespace(grid_meter="3/4")),
                status=MagicMock(),
            )
            with patch("musicxml.ui_hook.filedialog.asksaveasfilename", return_value=str(out_html)), patch(
                "musicxml.ui_hook.webbrowser.open"
            ) as open_url:
                save_musicxml(win)
            self.assertTrue(out_html.is_file())
            open_url.assert_called_once()

            with patch("musicxml.ui_hook._ask_view_choice", return_value="html"), patch(
                "musicxml.ui_hook.webbrowser.open"
            ) as open_url:
                view_score(win)
            preview = Path(folder) / "score_preview.html"
            self.assertTrue(preview.is_file())
            html_text = preview.read_text(encoding="utf-8")
            self.assertIn("max-width:100%", html_text)
            self.assertIn(">3</text>", html_text)
            self.assertIn("𝄽", html_text)
            open_url.assert_called_once()

            # 8분음표 2개 연속 시 빔(stroke-width="3") 생성 확인
            from export.export_html import export_score_html
            beam_html = Path(folder) / "beam.html"
            eighths = [Note(0.0, 0.2, 60, "C4", 1.0), Note(0.25, 0.45, 62, "D4", 1.0)]
            export_score_html([Track("t", "melodic", folder, eighths)], str(beam_html), bpm=120.0, meter="4/4")
            self.assertIn('stroke-width="3"', beam_html.read_text(encoding="utf-8"))

        from musicxml.ui_hook import _ask_view_choice
        root, window = self.make_window()
        root.geometry("800x600+200+150")
        root.update_idletasks()
        with patch.object(tk.Toplevel, "wait_window", side_effect=lambda *a, **kw: None):
            orig_geo = tk.Toplevel.geometry
            geos = []
            def track_geo(self_dlg, *args):
                if args:
                    geos.append(args[0])
                return orig_geo(self_dlg, *args)
            with patch.object(tk.Toplevel, "geometry", track_geo):
                _ask_view_choice(window, True)
            self.assertTrue(geos and geos[-1].startswith("+"))
            gx, gy = (int(v) for v in geos[-1][1:].split("+"))
            self.assertGreaterEqual(gx, root.winfo_rootx())
            self.assertGreaterEqual(gy, root.winfo_rooty())

    def test_roll_and_staff_bpm_controls_sync_with_project(self):
        from models.project import Project

        root, window = self.make_window()
        note = Note(0.0, 2.0, 60, "C4", 1.0)
        prj = Project(source="song.wav", work_dir=".", bpm=100.0, notes=[note])
        window._on_done(prj)
        self.assertEqual(window.roll.bpm_var.get(), 100)
        self.assertEqual(window.staff.bpm_var.get(), 100)

        window.roll.bpm_var.set(105)
        window.roll._on_bpm_changed()
        self.assertEqual(window.roll.view.grid_bpm, 105.0)
        self.assertEqual(window.staff.bpm_var.get(), 105)
        self.assertEqual(prj.bpm, 105.0)

        window.staff.bpm_var.set(106)
        window.staff._on_bpm_changed()
        self.assertEqual(window.roll.view.grid_bpm, 106.0)
        window.notebook.select(window.roll)
        window._on_tab_changed()
        self.assertEqual(window.roll.bpm_var.get(), 106)
        self.assertEqual(prj.bpm, 106.0)

    def test_musicxml_key_estimation_and_rhythm_legato_cleanup(self):
        from musicxml.builder import estimate_fifths, export_musicxml
        from musicxml.timebase import split_measures, to_elements

        # F장조(Bb=58 포함) 음계 -> fifths == -1 및 Bb 표기(B, alter=-1)
        f_major = [
            Note(0.0, 0.5, 53, "F3", 1.0), Note(0.5, 1.0, 55, "G3", 1.0),
            Note(1.0, 1.5, 57, "A3", 1.0), Note(1.5, 2.0, 58, "A#3", 1.0),
            Note(2.0, 2.5, 60, "C4", 1.0),
        ]
        self.assertEqual(estimate_fifths(f_major), -1)
        with tempfile.TemporaryDirectory() as folder:
            xml_f = Path(folder) / "f_maj.musicxml"
            export_musicxml(f_major, str(xml_f), bpm=120.0)
            text = xml_f.read_text(encoding="utf-8")
            self.assertIn("<fifths>-1</fifths>", text)
            self.assertIn("<step>B</step>", text)
            self.assertIn("<alter>-1</alter>", text)

        # 짧은 공백(0.25s = 8분쉼표 1개, BPM 120)은 앞 음표에 연결되고 쉼표로 남지 않음
        short_gap = [Note(0.0, 0.5, 60, "C4", 1.0), Note(0.75, 1.25, 62, "D4", 1.0)]
        elems = to_elements(short_gap, bpm=120.0, offset=0.0)
        self.assertEqual(len(elems), 2)
        self.assertEqual(elems[0][1], 6)  # 4 + 2 (8분쉼표 흡수)
        measures = split_measures(elems)
        self.assertEqual(sum(d for _, d, _, _ in measures[0]), 16)

    def test_guitar_and_bass_tab_musicxml_and_html(self):
        from export.export_html import export_score_html
        from musicxml.builder import export_musicxml
        from musicxml.tab import compute_tab_positions

        notes = [Note(0.0, 0.5, 40, "E2", 1.0), Note(0.5, 1.0, 45, "A2", 1.0)]
        pos = compute_tab_positions(notes, "Guitar")
        self.assertEqual(pos[id(notes[0])], (6, 0))
        self.assertEqual(pos[id(notes[1])], (5, 0))

        with tempfile.TemporaryDirectory() as folder:
            xml_tab = Path(folder) / "guitar_tab.musicxml"
            export_musicxml(notes, str(xml_tab), part_name="Guitar")
            xml_text = xml_tab.read_text(encoding="utf-8")
            self.assertIn("<staves>2</staves>", xml_text)
            self.assertIn("<sign>TAB</sign>", xml_text)
            self.assertIn("<string>6</string>", xml_text)
            self.assertIn("<fret>0</fret>", xml_text)

            html_tab = Path(folder) / "guitar_tab.html"
            trk = Track("Guitar", "melodic", folder, notes)
            trk._timbre = "guitar"
            export_score_html([trk], str(html_tab), bpm=120.0, meter="4/4")
            html_text = html_tab.read_text(encoding="utf-8")
            self.assertIn(">T</text>", html_text)
            self.assertIn(">0</text>", html_text)

    def test_lyrics_hallucination_filter_and_language_pass_through(self):
        from lyrics import config as lyr_cfg

        self.assertIsNone(lyr_cfg.LANGUAGE)
        self.assertTrue(lyr_cfg.should_drop(-0.5, "고맙습니다."))
        self.assertTrue(lyr_cfg.should_drop(-0.5, "박수"))
        self.assertFalse(lyr_cfg.should_drop(-0.5, "Stairway to heaven"))

        root, window = self.make_window()
        with patch.object(tk.Toplevel, "wait_window", side_effect=lambda *a, **kw: None):
            orig_cb = ttk.Combobox
            captured_values = []
            def capture_cb(*args, **kwargs):
                captured_values.append(kwargs.get("values", []))
                return orig_cb(*args, **kwargs)
            with patch("ui.main_window.ttk.Combobox", side_effect=capture_cb):
                window._ask_lyrics_language()
            self.assertEqual(len(captured_values[0]), 16)
        window.project = SimpleNamespace(analysis_wav="a.wav", work_dir=".", notes=[])
        with patch.object(window, "_ask_lyrics_language", return_value="en"), patch.object(
            window.lyrics, "run"
        ) as run_lyr:
            window.extract_lyrics()
            self.assertEqual(run_lyr.call_args.kwargs.get("language"), "en")

    def test_lyrics_english_syllables_melisma_and_musicxml_tags(self):
        from lyrics.aligner import align, split_syllables
        from musicxml.builder import export_musicxml

        self.assertEqual(split_syllables("heaven"), ["hea", "ven"])
        self.assertEqual(split_syllables("love"), ["love"])
        self.assertEqual(split_syllables("사랑해."), ["사", "랑", "해."])

        n1 = Note(0.0, 0.5, 60, "C4", 1.0)
        n2 = Note(0.5, 1.0, 62, "D4", 1.0)
        n3 = Note(1.0, 1.5, 64, "E4", 1.0)
        align([n1, n2, n3], [{"text": "heaven", "start": 0.0, "end": 1.4}])
        self.assertEqual(n1.lyric, "hea-")
        self.assertEqual(n2.lyric, "ven")
        self.assertEqual(n3.lyric, "_")

        with tempfile.TemporaryDirectory() as folder:
            xml_lyr = Path(folder) / "lyrics.musicxml"
            export_musicxml([n1, n2, n3], str(xml_lyr), bpm=120.0)
            text = xml_lyr.read_text(encoding="utf-8")
            self.assertIn("<syllabic>begin</syllabic>", text)
            self.assertIn("<text>hea</text>", text)
            self.assertIn("<extend />", text)

            # 3음절 가사(begin -> middle -> end) 및 3/4 박자표 연동 확인
            m1 = Note(0.0, 0.5, 60, "C4", 1.0, lyric="to-")
            m2 = Note(0.5, 1.0, 62, "D4", 1.0, lyric="ge-")
            m3 = Note(1.0, 1.5, 64, "E4", 1.0, lyric="ther")
            xml_34 = Path(folder) / "meter_3_4.musicxml"
            export_musicxml([m1, m2, m3], str(xml_34), bpm=120.0, meter="3/4", part_name="Guitar")
            t34 = xml_34.read_text(encoding="utf-8")
            self.assertIn("<beats>3</beats>", t34)
            self.assertIn("<beat-type>4</beat-type>", t34)
            self.assertIn("<duration>12</duration>", t34)
            self.assertIn("<syllabic>middle</syllabic>", t34)
            self.assertIn("<syllabic>end</syllabic>", t34)

    def test_ensemble_edit_track_syncs_back_on_roll_or_staff_changes(self):
        root, window = self.make_window()
        n1 = Note(0.5, 1.0, 60, "C4", 1.0)
        n2 = Note(1.5, 2.0, 62, "D4", 1.0)
        trk = Track("Guitar", "melodic", "track_1_dir", [n1, n2])
        window.ensemble._tracks = [trk]
        window.ensemble._edit_track(trk)
        self.assertIs(window.ensemble._editing_track, trk)

        # 피아노롤에서 음표 1개 삭제 후 합주 트랙에 즉시 반영 확인
        window.roll.ctrl.sel = [window.roll.get_notes()[1]]
        window.roll.ctrl._delete(None)
        self.assertEqual(len(trk.notes), 1)
        self.assertEqual(trk.notes[0].midi, 60)

        # 반음 이동도 즉시 반영 확인
        window.roll.ctrl.sel = [window.roll.get_notes()[0]]
        window.roll.ctrl._semi(2)
        self.assertEqual(trk.notes[0].midi, 62)

    def test_chromagram_chord_estimation_and_score_harmony_output(self):
        from core.chords import estimate_chords_for_tracks
        from export.export_html import export_score_html
        from musicxml.builder import export_musicxml

        sr = 16000
        t = np.arange(sr * 2) / sr
        c_maj = sum(0.25 * np.sin(2 * np.pi * f * t) for f in (261.63, 329.63, 392.00))
        a_min = sum(0.25 * np.sin(2 * np.pi * f * t) for f in (220.00, 261.63, 329.63))
        audio = np.concatenate([c_maj, a_min]).astype("float32")
        with tempfile.TemporaryDirectory() as folder:
            g_dir = Path(folder) / "guitar"
            g_dir.mkdir()
            sf.write(str(g_dir / "analysis.wav"), audio, sr)
            trk = Track("Guitar", "melodic", str(g_dir), [Note(0.0, 1.5, 60, "C4", 1.0), Note(2.0, 3.5, 57, "A3", 1.0)])
            trk._timbre = "guitar"
            chords = estimate_chords_for_tracks([trk], bpm=120.0, meter="4/4")
            self.assertEqual(chords[:2], ["C", "Am"])

            xml_p = Path(folder) / "chords.musicxml"
            export_musicxml(trk.notes, str(xml_p), bpm=120.0, chords=chords)
            xml_text = xml_p.read_text(encoding="utf-8")
            self.assertIn("<harmony>", xml_text)
            self.assertIn("<root-step>C</root-step>", xml_text)
            self.assertIn("<kind>minor</kind>", xml_text)

            html_p = Path(folder) / "chords.html"
            export_score_html([trk], str(html_p), bpm=120.0, meter="4/4", chords=chords)
            html_text = html_p.read_text(encoding="utf-8")
            self.assertIn(">C</text>", html_text)
            self.assertIn(">Am</text>", html_text)

    def test_staff_double_click_edits_lyric_and_supports_undo(self):
        root, window = self.make_window()
        note = Note(0.5, 1.0, 60, "C4", 1.0, lyric="old")
        window.roll.set_notes([note])
        window.staff.refresh()
        self.assertTrue(window.staff.canvas.bind("<Double-Button-1>"))
        x = window.staff._hits[0][0]
        with patch("tkinter.simpledialog.askstring", return_value="새가사"):
            window.staff._double_click(SimpleNamespace(x=x, y=100))
        self.assertEqual(note.lyric, "새가사")
        window.roll.ctrl._undo(None)
        self.assertEqual(window.roll.get_notes()[0].lyric, "old")

        # 빈 곳 더블클릭 시 새 음표 추가 및 Ctrl+D 바인딩 확인
        from staffview import render as staff_render
        y_g4, _ = staff_render.note_y(67)
        self.assertEqual(staff_render.y_to_midi(y_g4), 67)
        self.assertTrue(window.staff.canvas.bind("<Control-d>"))
        with patch("staffview.panel.player.play_tone") as tone:
            window.staff._double_click(SimpleNamespace(x=staff_render.PAD_X + 120, y=y_g4))
            tone.assert_called_once()
        self.assertEqual(len(window.roll.get_notes()), 2)

    def test_new_score_and_pianoroll_add_and_duplicate_notes(self):
        import shutil

        root, window = self.make_window()
        window.new_score()
        self.addCleanup(lambda: shutil.rmtree(window.project.work_dir, ignore_errors=True))
        self.assertIsNotNone(window.project)
        self.assertEqual(window.roll.get_notes(), [])

        with patch("pianoroll.controller.player.play_tone") as tone:
            x = window.roll.view.x(0.5)
            y = window.roll.view.y(64)
            window.roll.ctrl._edit_lyric(SimpleNamespace(x=x, y=y))
            tone.assert_called_once()
        notes = window.roll.get_notes()
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0].midi, 64)

        self.assertEqual(window.roll.ctrl._duplicate(), "break")
        self.assertEqual(len(window.roll.get_notes()), 2)
        self.assertGreater(window.roll.get_notes()[1].start, notes[0].start)
        window.roll.ctrl._undo(None)
        self.assertEqual(len(window.roll.get_notes()), 1)

    def test_stop_backend_failure_is_reported_without_clearing_state(self):
        root, window = self.make_window()
        panel = window.ensemble
        note = Note(0, 10, 60, "C4", 1.0)
        panel._tracks = [Track("piano", "melodic", ".", [note])]
        with patch("ui.ensemble_panel.player.play_mix", return_value=10):
            panel.play_all()
        with patch("ui.ensemble_panel.player.stop", side_effect=RuntimeError("stop failed")), patch(
            "ui.ensemble_panel.messagebox.showerror"
        ) as error:
            self.assertFalse(panel.stop())
        error.assert_called_once()
        self.assertEqual(panel._play_mode, "midi")
        self.assertIsNotNone(panel._ph_job)
        with patch("ui.ensemble_panel.player.stop"):
            panel.stop()

    def test_missing_original_audio_is_reported(self):
        root, window = self.make_window()
        panel = window.ensemble
        with tempfile.TemporaryDirectory() as folder:
            panel._tracks = [Track("missing", "melodic", folder, [])]
            with patch("ui.ensemble_panel.messagebox.showerror") as error:
                panel.play_audio_all()
            error.assert_called_once()
            self.assertIn("analysis.wav", error.call_args.args[1])
            self.assertIsNone(panel._play_mode)
            with self.assertRaises(FileNotFoundError):
                player.mix_audio_files([str(Path(folder) / "missing.wav")])

    def test_windows_stop_uses_supported_call_and_surfaces_errors(self):
        try:
            import winsound
        except ImportError:
            self.skipTest("winsound is unavailable")
        with patch.object(winsound, "PlaySound") as play:
            player.stop()
            play.assert_called_once_with(None, 0)
        with patch.object(winsound, "PlaySound", side_effect=RuntimeError("failed")), self.assertLogs(
            "playback.player", level="ERROR"
        ):
            with self.assertRaises(RuntimeError):
                player.stop()

    @patch("ui.ensemble_panel.messagebox.showwarning")
    def test_analysis_progress_keeps_order_and_reports_failure(self, warning):
        events = queue.Queue()
        first, second = object(), object()
        events.put(("done", 1, second, SimpleNamespace(bpm=90), 1, 3))
        events.put(("error", 2, "bad file", 2, 3))
        events.put(("done", 0, first, SimpleNamespace(bpm=120), 3, 3))
        events.put(("finished",))
        panel = SimpleNamespace(
            _add_queue=events, _add_initial_count=0, _add_first_index=None,
            _tracks=[], _add_entries=[], _add_errors=[], _add_paths=["a", "b", "c"],
            _set_add_state=MagicMock(), _rebuild_controls=MagicMock(), redraw=MagicMock(),
            _main=SimpleNamespace(status=MagicMock()), bpm_var=MagicMock(), _adding=True,
            btn_add=MagicMock(), btn_load=MagicMock(), _add_window=MagicMock(),
        )
        EnsemblePanel._poll_add_tracks(panel)
        self.assertEqual(panel._tracks, [first, second])
        self.assertEqual(panel._base_bpm, 120)
        self.assertIn("실패 1개", panel._main.status.set.call_args.args[0])
        self.assertIn("c: bad file", warning.call_args.args[1])
        panel._add_window.destroy.assert_not_called()

    def test_success_closes_progress_window_and_keeps_summary(self):
        events = queue.Queue()
        events.put(("finished",))
        window = MagicMock()
        window.winfo_exists.return_value = True
        panel = SimpleNamespace(
            _add_queue=events, _add_entries=[object()], _add_errors=[],
            _add_window=window, _main=SimpleNamespace(status=MagicMock()),
            _adding=True, btn_add=MagicMock(), btn_load=MagicMock(),
        )
        EnsemblePanel._poll_add_tracks(panel)
        window.destroy.assert_called_once()
        self.assertIn("성공 1개", panel._main.status.set.call_args.args[0])

    def test_success_handles_manually_closed_progress_window(self):
        events = queue.Queue()
        events.put(("finished",))
        window = MagicMock()
        window.winfo_exists.return_value = False
        panel = SimpleNamespace(
            _add_queue=events, _add_entries=[object()], _add_errors=[],
            _add_window=window, _main=SimpleNamespace(status=MagicMock()),
            _adding=True, btn_add=MagicMock(), btn_load=MagicMock(),
        )
        EnsemblePanel._poll_add_tracks(panel)
        window.destroy.assert_not_called()

    def test_real_progress_window_closes_only_on_success(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        root.withdraw()
        try:
            app = MainWindow(root)
            panel = app.ensemble
            for errors in ([], ["bad file"]):
                with self.subTest(errors=errors):
                    progress = tk.Toplevel(root)
                    progress.withdraw()
                    panel._add_window = progress
                    panel._add_errors = errors
                    panel._add_entries = []
                    panel._add_queue.put(("finished",))
                    with patch("ui.ensemble_panel.messagebox.showwarning") as warning:
                        panel._poll_add_tracks()
                    self.assertEqual(bool(progress.winfo_exists()), bool(errors))
                    self.assertEqual(warning.called, bool(errors))
        finally:
            root.destroy()

    def test_rust_daemon_accepts_korean_filenames(self):
        try:
            with tempfile.TemporaryDirectory(suffix="_음원") as folder:
                work = Path(folder)
                wav = work / "악기.wav"
                time = np.arange(16000) / 16000
                sf.write(wav, (0.25 * np.sin(2 * np.pi * 440 * time)).astype("float32"), 16000)
                engine_runner.run_batch(
                    str(wav), str(work / "음높이.json"),
                    str(work / "음표.json"), str(work / "박자.json"),
                )
                self.assertTrue((work / "박자.json").is_file())
        finally:
            engine_runner._close_daemons()


if __name__ == "__main__":
    unittest.main()
