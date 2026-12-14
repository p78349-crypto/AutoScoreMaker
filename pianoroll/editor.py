"""노트 편집 연산 (이동/길이/병합/분리/삭제/이조 + 실행취소).

UI에 독립적인 순수 편집 로직. Note 객체를 제자리 수정한다.
"""

from dataclasses import replace

from models.note import Note, midi_to_name

MAX_UNDO = 50
MIN_LEN = 0.02  # 최소 음표 길이(초)


class NoteEditor:
    """노트 목록 편집기. 모든 연산 전 snapshot() 호출로 undo 지원."""

    def __init__(self, notes: list[Note] | None = None):
        self.notes: list[Note] = list(notes or [])
        self._undo: list[list[Note]] = []

    def set_notes(self, notes: list[Note]) -> None:
        self.notes = list(notes)
        self._undo.clear()

    def snapshot(self) -> None:
        self._undo.append([replace(n) for n in self.notes])
        if len(self._undo) > MAX_UNDO:
            self._undo.pop(0)

    def undo(self) -> bool:
        if not self._undo:
            return False
        self.notes = self._undo.pop()
        return True

    def drop_snapshot(self) -> None:
        """직전 snapshot 무효화 (연산 미수행 시)."""
        if self._undo:
            self._undo.pop()

    def sort(self) -> None:
        self.notes.sort(key=lambda n: (n.start, n.midi))

    # ---------- 연산 ----------

    def move(
        self, notes: list[Note], dt: float, dsemi: int
    ) -> None:
        """시간 dt(초)·피치 dsemi(반음) 만큼 이동."""
        for n in notes:
            start = max(0.0, n.start + dt)
            n.end = start + n.duration
            n.start = start
        self.transpose(notes, dsemi)

    def transpose(
        self, notes: list[Note], dsemi: int
    ) -> None:
        if not dsemi:
            return
        for n in notes:
            n.midi = int(min(127, max(0, n.midi + dsemi)))
            n.name = midi_to_name(n.midi)

    def resize(self, note: Note, new_end: float) -> None:
        note.end = max(note.start + MIN_LEN, new_end)

    def replace(
        self, notes: list[Note], midi: int
    ) -> None:
        """선택 음표의 피치를 새 MIDI 번호로 교체."""
        midi = int(min(127, max(0, midi)))
        for n in notes:
            n.midi = midi
            n.name = midi_to_name(midi)

    def add_note(
        self, start: float, end: float, midi: int
    ) -> Note:
        """새 음표를 추가하고 시작 시각 순으로 정렬."""
        m = int(min(127, max(0, midi)))
        s = max(0.0, round(start, 3))
        e = max(s + MIN_LEN, round(end, 3))
        n = Note(
            start=s, end=e, midi=m,
            name=midi_to_name(m), confidence=1.0,
        )
        self.notes.append(n)
        self.sort()
        return n

    def duplicate(self, sel: list[Note]) -> list[Note]:
        """선택 음표들을 직후 위치에 복제."""
        if not sel:
            return []
        s0 = min(n.start for n in sel)
        e0 = max(n.end for n in sel)
        shift = max(MIN_LEN, e0 - s0)
        copies: list[Note] = []
        for n in sel:
            c = replace(
                n,
                start=round(n.start + shift, 3),
                end=round(n.end + shift, 3),
            )
            self.notes.append(c)
            copies.append(c)
        self.sort()
        return copies

    def delete(self, sel: list[Note]) -> None:
        dead = {id(n) for n in sel}
        self.notes = [
            n for n in self.notes if id(n) not in dead
        ]

    def merge(self, sel: list[Note]) -> Note | None:
        """선택 음표들을 하나로 병합. 피치는 가장 긴 음표 기준."""
        if len(sel) < 2:
            return None
        longest = max(sel, key=lambda n: n.duration)
        total = sum(n.duration for n in sel) or 1.0
        conf = sum(
            n.confidence * n.duration for n in sel
        ) / total
        merged = Note(
            start=min(n.start for n in sel),
            end=max(n.end for n in sel),
            midi=longest.midi,
            name=midi_to_name(longest.midi),
            confidence=conf,
            lyric="".join(
                n.lyric for n in
                sorted(sel, key=lambda x: x.start)
            ),
        )
        self.delete(sel)
        self.notes.append(merged)
        self.sort()
        return merged

    def split(self, note: Note, t: float) -> Note | None:
        """시각 t에서 음표 분리. 뒤쪽 음표 반환."""
        if not (note.start + MIN_LEN < t < note.end - MIN_LEN):
            return None
        tail = Note(
            start=t,
            end=note.end,
            midi=note.midi,
            name=note.name,
            confidence=note.confidence,
        )
        note.end = t
        self.notes.append(tail)
        self.sort()
        return tail
