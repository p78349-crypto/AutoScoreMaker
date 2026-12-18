# encoding: utf-8
"""AutoScoreMaker/structure 모듈 단위 테스트."""
from __future__ import annotations

import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from structure import (
    SongStructure,
    analyze_wav_structure,
    filter_lyrics_segments,
    filter_spoken_notes,
    to_staff_markers,
)


def _write_wav(path: Path, sec: float = 4.0) -> None:
    sr = 16000
    t = np.linspace(0.0, sec, int(sr * sec), endpoint=False)
    sig = (0.25 * np.sin(2.0 * np.pi * 440.0 * t) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(sig.tobytes())


def _fake_predictor(
    _wav: np.ndarray, _offset: float
) -> list[tuple[float, float, dict[str, float]]]:
    return [
        (0.0, 2.5, {"Music": 0.85, "Piano": 0.70}),
        (2.5, 6.0, {"Singing": 0.88, "Music": 0.75, "Piano": 0.60}),
        (6.0, 8.5, {"Music": 0.82, "Piano": 0.65}),
        (8.5, 11.0, {"Speech": 0.90}),
    ]


class TestSongStructure(unittest.TestCase):
    """곡 구조 분석 및 가사/노트/악보 연계 검증."""

    def test_sections_and_integrations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "song.wav"
            out_json = Path(tmp) / "structure.json"
            _write_wav(wav, 11.0)
            st = analyze_wav_structure(
                wav,
                out_json=out_json,
                predictor_override=_fake_predictor,
                min_section_sec=2.0,
            )
            self.assertTrue(out_json.is_file())
            loaded = SongStructure.load_json(out_json)
            types = [s.section_type for s in loaded.sections]
            self.assertEqual(
                types, ["intro", "vocal", "instrumental", "spoken"]
            )
            self.assertEqual(loaded.recommended_preset, "piano")

            lyrics = [
                {"start": 0.5, "end": 2.0, "text": "전주 환각"},
                {"start": 3.0, "end": 5.0, "text": "진짜 가사"},
            ]
            kept_l = filter_lyrics_segments(lyrics, loaded)
            self.assertEqual([x["text"] for x in kept_l], ["진짜 가사"])

            notes = [
                {"start": 3.0, "end": 3.5, "midi": 60},
                {"start": 9.0, "end": 10.0, "midi": 55},
            ]
            kept_n = filter_spoken_notes(notes, loaded)
            self.assertEqual(len(kept_n), 1)
            self.assertEqual(kept_n[0]["midi"], 60)
            self.assertEqual(to_staff_markers(loaded)[0]["label"], "전주")

    def test_real_yamnet_onnx_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "real.wav"
            _write_wav(wav, 3.0)
            st = analyze_wav_structure(wav, min_section_sec=1.0)
            self.assertAlmostEqual(st.duration_sec, 3.0, places=1)


if __name__ == "__main__":
    unittest.main()
