"""스템 1개 채보: 멜로디(F0) 또는 드럼(온셋)."""

import json
import logging
from pathlib import Path

from core import audio_loader, engine_runner, note_refiner
from models.note import Note, midi_to_name
from multitrack.presets import PRESETS

log = logging.getLogger(__name__)

DRUM_NOTE = 38   # GM: Acoustic Snare (일반 타격)
DRUM_LEN = 0.1


def transcribe_stem(
    src: str, work_dir: str, kind: str
) -> list[Note]:
    """스템 채보 + notes_clean.json 저장."""
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    wav = str(work / "analysis.wav")
    audio_loader.load_for_analysis(src, wav)

    if kind == "drum":
        notes = _drum_notes(wav, work)
    else:
        notes = _melodic_notes(wav, work, kind)
    save_notes(str(work), notes)
    return notes


def save_notes(work_dir: str, notes: list[Note]) -> None:
    path = Path(work_dir) / "notes_clean.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {"notes": [n.to_dict() for n in notes]},
            f, ensure_ascii=False, indent=1,
        )


def load_notes(work_dir: str) -> list[Note]:
    path = Path(work_dir) / "notes_clean.json"
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return [Note.from_dict(d) for d in data["notes"]]


def _melodic_notes(
    wav: str, work: Path, kind: str
) -> list[Note]:
    p = PRESETS[kind]
    pitch = str(work / "pitch.json")
    raw = str(work / "notes_raw.json")
    engine_runner.run_f0(
        wav, pitch,
        fmin=p["fmin"], fmax=p["fmax"], frame=p["frame"],
    )
    notes = engine_runner.run_boundary(wav, pitch, raw)
    refined = note_refiner.refine(notes)
    log.info("%s: %d notes", kind, len(refined))
    return refined


def _drum_notes(wav: str, work: Path) -> list[Note]:
    onset_out = str(work / "onsets.json")
    onsets = engine_runner.run_onset(wav, onset_out)
    notes = [
        Note(
            start=t,
            end=t + DRUM_LEN,
            midi=DRUM_NOTE,
            name=midi_to_name(DRUM_NOTE),
            confidence=1.0,
        )
        for t in onsets
    ]
    log.info("drum: %d hits", len(notes))
    return notes
