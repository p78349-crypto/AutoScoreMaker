# encoding: utf-8
"""선택 구간 내 음표 이동·배치·피치 수정 및 Undo 스택."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from models.note import Note, midi_to_name


class SegmentNoteEditor:
    """파형 동기화 창에서 음표 이동/길이/음높이 편집 및 Undo 관리."""

    def __init__(self, notes: list[Any]) -> None:
        self.notes = notes
        self._undo_stack: list[tuple[Any, ...]] = []

    def notes_in_range(self, t0: float, t1: float) -> list[Any]:
        return [n for n in self.notes if n.end > t0 and n.start < t1]

    def move_note(
        self,
        note: Any,
        dt_sec: float = 0.0,
        d_midi: int = 0,
    ) -> tuple[float, float]:
        """음표 시간(dt_sec) 및 음높이(d_midi) 이동 후 Dirty 구간 반환."""
        old_st, old_en, old_m = note.start, note.end, note.midi
        self._undo_stack.append(("move", note, old_st, old_en, old_m))

        dur = max(0.04, old_en - old_st)
        new_st = max(0.0, round(old_st + dt_sec, 3))
        note.start = new_st
        note.end = round(new_st + dur, 3)
        note.midi = max(0, min(127, old_m + d_midi))
        note.name = midi_to_name(note.midi)

        return (min(old_st, note.start), max(old_en, note.end))

    def add_note(self, note: Note) -> tuple[float, float]:
        """음표 추가 후 Dirty 구간 반환 (Undo 지원)."""
        snapshot = [replace(n) for n in self.notes]
        self._undo_stack.append(("replace", snapshot, note.start, note.end))
        self.notes.append(note)
        self.notes.sort(key=lambda n: (n.start, n.midi))
        return (note.start, note.end)

    def delete_note(self, note: Any) -> tuple[float, float] | None:
        """선택 음표 삭제 후 Dirty 구간 반환 (Undo 지원)."""
        if note not in self.notes:
            return None
        snapshot = [replace(n) for n in self.notes]
        dirty = (note.start, note.end)
        self._undo_stack.append(("replace", snapshot, dirty[0], dirty[1]))
        self.notes.remove(note)
        return dirty

    def replace_range(
        self,
        t0: float,
        t1: float,
        new_notes: list[Any],
    ) -> tuple[float, float]:
        """[t0, t1] 구간 음표를 new_notes로 교체하고 Dirty 구간 반환 (Undo 지원)."""
        snapshot = [replace(n) for n in self.notes]
        self._undo_stack.append(("replace", snapshot, t0, t1))

        kept = [n for n in self.notes if n.end <= t0 or n.start >= t1]
        merged = sorted(kept + list(new_notes), key=lambda n: (n.start, n.midi))
        self.notes[:] = merged
        return (t0, t1)

    def undo(self) -> tuple[float, float] | None:
        """마지막 편집 되돌리기 후 Dirty 구간 반환."""
        if not self._undo_stack:
            return None
        entry = self._undo_stack.pop()
        if entry[0] == "replace":
            _, snapshot, t0, t1 = entry
            self.notes[:] = snapshot
            return (t0, t1)
        _, note, st, en, midi = entry
        dirty = (min(note.start, st), max(note.end, en))
        note.start = st
        note.end = en
        note.midi = midi
        note.name = midi_to_name(midi)
        return dirty
