"""Piano Roll 마우스/키보드 입력 → NoteEditor 연산 연결."""

import logging
from typing import Callable

from models.note import Note
from pianoroll.editor import NoteEditor
from pianoroll.view import PianoRollView
from playback import player

log = logging.getLogger(__name__)


class PianoRollController:
    """편집 상호작용. 변경 시 on_change() 호출."""

    def __init__(
        self,
        view: PianoRollView,
        editor: NoteEditor,
        on_change: Callable[[], None] = lambda: None,
    ):
        self.view = view
        self.editor = editor
        self.on_change = on_change
        self.sel: list[Note] = []
        self.audio_path = ""   # 원본(분석용) WAV 경로
        self._drag: dict | None = None
        self._bind()

    def _bind(self) -> None:
        c = self.view.canvas
        c.bind("<Button-1>", self._press)
        c.bind("<Double-Button-1>", self._edit_lyric)
        c.bind("<B1-Motion>", self._motion)
        c.bind("<ButtonRelease-1>", self._release)
        c.bind("<Button-3>", self._split_at)
        c.bind("<Delete>", self._delete)
        c.bind("<Key-m>", self._merge)
        c.bind("<Up>", lambda e: self._semi(1))
        c.bind("<Down>", lambda e: self._semi(-1))
        c.bind("<Left>", lambda e: self._move_x(-1))
        c.bind("<Right>", lambda e: self._move_x(1))
        c.bind("<Control-Up>", lambda e: self._semi(12))
        c.bind("<Control-Down>", lambda e: self._semi(-12))
        c.bind("<Control-z>", self._undo)
        c.bind("<Control-d>", self._duplicate)
        c.bind("<space>", self._play_original)
        c.bind("<Return>", self._play_tone)
        c.bind("<Escape>", self._stop_playback)
        c.bind("<Key-r>", self._replace)
        c.bind(
            "<Control-MouseWheel>",
            lambda e: self.zoom(1.25 if e.delta > 0 else 0.8),
        )

    # ---------- 공개 ----------

    def refresh(self) -> None:
        alive = {id(n) for n in self.editor.notes}
        self.sel = [n for n in self.sel if id(n) in alive]
        self.view.redraw(self.editor.notes, self.sel)

    def zoom(self, factor: float) -> None:
        self.view.pps = min(
            400.0, max(20.0, self.view.pps * factor)
        )
        self.refresh()

    # ---------- 마우스 ----------

    def _coords(self, event) -> tuple[float, float]:
        c = self.view.canvas
        return c.canvasx(event.x), c.canvasy(event.y)

    def _press(self, event) -> None:
        self.view.canvas.focus_set()
        cx, cy = self._coords(event)
        note, zone = self.view.hit(
            cx, cy, self.editor.notes
        )
        if note is None:
            self.sel = []
            self._drag = None
            self.refresh()
            return
        if event.state & 0x0001:  # Shift: 토글 선택
            if note in self.sel:
                self.sel.remove(note)
            else:
                self.sel.append(note)
        elif note not in self.sel:
            self.sel = [note]
        self._drag = {
            "mode": zone,
            "note": note,
            "t": self.view.time_at(cx),
            "midi": self.view.midi_at(cy),
            "moved": False,
        }
        self.refresh()

    def _motion(self, event) -> None:
        d = self._drag
        if not d:
            return
        cx, cy = self._coords(event)
        t = self.view.time_at(cx)
        if not d["moved"]:
            self.editor.snapshot()
            d["moved"] = True
        if d["mode"] == "resize":
            self.editor.resize(d["note"], t)
        else:
            dt = t - d["t"]
            dsemi = self.view.midi_at(cy) - d["midi"]
            self.editor.move(self.sel, dt, dsemi)
            d["t"] = t
            d["midi"] += dsemi
        self.view.redraw(self.editor.notes, self.sel)

    def _release(self, event) -> None:
        if self._drag and self._drag["moved"]:
            self.editor.sort()
            self._changed()
        self._drag = None

    def edit_note_lyric(self, note: Note, parent=None) -> bool:
        """가사 입력 대화상자를 띄워 선택 음표의 가사를 수정."""
        from tkinter import simpledialog

        txt = simpledialog.askstring(
            "가사 수정",
            f"{note.name} ({note.start:.2f}s) 가사:",
            initialvalue=note.lyric,
            parent=parent or self.view.canvas,
        )
        if txt is None or txt.strip() == note.lyric:
            return False
        self.editor.snapshot()
        note.lyric = txt.strip()
        self._changed()
        return True

    def _edit_lyric(self, event) -> None:
        """더블클릭: 음표 위면 가사 수정, 빈 곳이면 새 음표 추가."""
        cx, cy = self._coords(event)
        note, _ = self.view.hit(cx, cy, self.editor.notes)
        if note is None:
            self._add_note_at(cx, cy)
            return
        self._drag = None
        self.edit_note_lyric(note, self.view.canvas)

    def _add_note_at(self, cx: float, cy: float) -> None:
        bpm = self.view.grid_bpm or 120.0
        beat = 60.0 / bpm
        step = beat / 4.0
        t = round(self.view.time_at(cx) / step) * step
        midi = self.view.midi_at(cy)
        self.editor.snapshot()
        n = self.editor.add_note(t, t + beat * 0.5, midi)
        self.sel = [n]
        self._changed()
        player.play_tone(n.midi, 0.3)

    def _duplicate(self, event=None) -> str:
        if not self.sel:
            return "break"
        self.editor.snapshot()
        self.sel = self.editor.duplicate(self.sel)
        self._changed()
        return "break"

    def _split_at(self, event) -> None:
        cx, cy = self._coords(event)
        note, _ = self.view.hit(cx, cy, self.editor.notes)
        if note is None:
            return
        self.editor.snapshot()
        tail = self.editor.split(
            note, self.view.time_at(cx)
        )
        if tail is None:
            self.editor.drop_snapshot()
            return
        self._changed()

    # ---------- 키보드 ----------

    def _delete(self, event) -> None:
        if not self.sel:
            return
        self.editor.snapshot()
        self.editor.delete(self.sel)
        self.sel = []
        self._changed()

    def _merge(self, event) -> None:
        if len(self.sel) < 2:
            return
        self.editor.snapshot()
        merged = self.editor.merge(self.sel)
        self.sel = [merged] if merged else []
        self._changed()

    def _semi(self, dsemi: int) -> str:
        if not self.sel:
            return "break"
        self.editor.snapshot()
        self.editor.transpose(self.sel, dsemi)
        self._changed()
        return "break"

    def _move_x(self, direction: int) -> str:
        if not self.sel:
            return "break"
        bpm = self.view.grid_bpm or 120.0
        dt = direction * (60.0 / bpm / 4.0)
        before = [(n.start, n.end) for n in self.sel]
        self.editor.snapshot()
        self.editor.move(self.sel, dt, 0)
        if [(n.start, n.end) for n in self.sel] == before:
            self.editor.drop_snapshot()
            return "break"
        self.editor.sort()
        self._changed()
        return "break"

    def _undo(self, event) -> None:
        if self.editor.undo():
            self.sel = []
            self._changed()

    def _replace(self, event) -> None:
        """R키: 선택 음표 교체 대화상자."""
        panel = getattr(self, "_panel", None)
        if panel is not None:
            panel.replace_selected()

    # ---------- 재생 ----------

    def _stop_playback(self, event=None) -> None:
        panel = getattr(self, "_panel", None)
        if panel is not None and hasattr(panel, "_stop"):
            panel._stop()
        else:
            player.stop()

    def _play_original(self, event=None) -> None:
        """Space: 선택 음표의 원본 가창 구간 재생."""
        if not self.sel or not self.audio_path:
            return
        start = min(n.start for n in self.sel)
        end = max(n.end for n in self.sel)
        player.play_segment(self.audio_path, start, end)

    def _play_tone(self, event=None) -> None:
        """Enter: 검출된 음표 피치(사인톤) 재생."""
        if not self.sel:
            return
        n = self.sel[0]
        player.play_tone(
            n.midi, max(0.3, min(1.5, n.duration))
        )

    def _changed(self) -> None:
        self.refresh()
        self.on_change()
