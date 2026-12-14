"""MIDI 내보내기 (mido, SMF Format 0)."""

import logging

import mido

from models.note import Note

log = logging.getLogger(__name__)

PPQN = 480


def export_midi(
    notes: list[Note], path: str, bpm: float = 120.0
) -> None:
    """음표 목록을 단일 트랙 MIDI 파일로 저장."""
    mid = mido.MidiFile(ticks_per_beat=PPQN)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage(
        "set_tempo", tempo=mido.bpm2tempo(bpm), time=0,
    ))

    events = []  # (tick, order, message종류, note, velocity)
    spb = 60.0 / bpm  # 초/박
    for n in notes:
        on_tick = int(round(n.start / spb * PPQN))
        off_tick = int(round(n.end / spb * PPQN))
        if off_tick <= on_tick:
            off_tick = on_tick + 1
        vel = int(40 + n.confidence * 60)
        events.append((off_tick, 0, "note_off", n.midi, 0))
        events.append((on_tick, 1, "note_on", n.midi, vel))
    events.sort(key=lambda e: (e[0], e[1]))

    prev_tick = 0
    for tick, _, kind, midi_no, vel in events:
        track.append(mido.Message(
            kind, note=midi_no, velocity=vel,
            time=tick - prev_tick,
        ))
        prev_tick = tick

    track.append(mido.MetaMessage("end_of_track", time=0))
    mid.save(path)
    log.info("MIDI 저장: %s (%d notes)", path, len(notes))
