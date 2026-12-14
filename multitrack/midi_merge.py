"""멀티트랙 MIDI 생성 (mido, Format 1)."""

import logging

import mido

from models.note import Note
from multitrack.presets import PROGRAMS

log = logging.getLogger(__name__)

PPQN = 480
DRUM_CH = 9  # GM 퍼커션 채널(10번, 0-base 9)

_KR2EN = {
    "보컬": "Vocal", "음성": "Vocal",
    "베이스": "Bass", "드럼": "Drums",
    "피아노": "Piano", "기타": "Guitar",
    "신스": "Synth",
}


def _ascii(name: str, kind: str) -> str:
    """mido 트랙명은 latin-1 전용 → 한글 변환/대체."""
    out = name
    for kr, en in _KR2EN.items():
        out = out.replace(kr, en)
    try:
        out.encode("latin-1")
        return out
    except UnicodeEncodeError:
        return kind


def export_multi(
    tracks: list[tuple[str, str, list[Note]]],
    path: str,
    bpm: float = 120.0,
) -> None:
    """(이름, 종류, 노트들) 목록 → 멀티트랙 MIDI."""
    mid = mido.MidiFile(ticks_per_beat=PPQN, type=1)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage(
        "set_tempo", tempo=mido.bpm2tempo(bpm), time=0,
    ))
    meta.append(mido.MetaMessage("end_of_track", time=0))
    mid.tracks.append(meta)

    for ch, (name, kind, notes) in enumerate(tracks):
        channel = DRUM_CH if kind == "drum" else (
            ch if ch < DRUM_CH else ch + 1
        )
        mid.tracks.append(
            _track(name, kind, notes, bpm, channel)
        )
    mid.save(path)
    log.info(
        "멀티트랙 MIDI: %s (%d트랙)", path, len(tracks),
    )


def _track(
    name: str, kind: str, notes: list[Note],
    bpm: float, channel: int,
) -> mido.MidiTrack:
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage(
        "track_name", name=_ascii(name, kind), time=0,
    ))
    if kind != "drum":
        tr.append(mido.Message(
            "program_change", channel=channel,
            program=PROGRAMS.get(kind, 0), time=0,
        ))
    spb = 60.0 / bpm
    events = []
    for n in notes:
        on = int(round(n.start / spb * PPQN))
        off = int(round(n.end / spb * PPQN))
        if off <= on:
            off = on + 1
        vel = int(40 + n.confidence * 60)
        events.append((off, 0, "note_off", n.midi, 0))
        events.append((on, 1, "note_on", n.midi, vel))
    events.sort(key=lambda e: (e[0], e[1]))
    prev = 0
    for tick, _, msg, midi_no, vel in events:
        tr.append(mido.Message(
            msg, note=midi_no, velocity=vel,
            channel=channel, time=tick - prev,
        ))
        prev = tick
    tr.append(mido.MetaMessage("end_of_track", time=0))
    return tr
