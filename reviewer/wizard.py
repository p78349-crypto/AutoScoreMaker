"""검수 도우미: 의심 음표를 하나씩 듣고 버튼으로 고치기.

드래그 없이 [맞음/반음/옥타브/삭제] 클릭만으로 검수.
"""

import logging
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from models.note import Note, name_to_midi
from playback import player

log = logging.getLogger(__name__)

SUSPECT = 0.8  # 이 미만 신뢰도만 검수 대상


class ReviewWizard(tk.Toplevel):
    """의심 음표 순회 검수 창."""

    def __init__(self, parent, ctrl):
        super().__init__(parent)
        self.ctrl = ctrl          # PianoRollController
        self.editor = ctrl.editor
        self.queue: list[Note] = sorted(
            (
                n for n in self.editor.notes
                if n.confidence < SUSPECT
            ),
            key=lambda n: n.start,
        )
        self.idx = 0
        self.title("검수 도우미")
        self.geometry("360x300")
        self.resizable(False, False)
        self._build()
        if self.queue:
            self._show()
        else:
            self.info.set("의심 음표가 없습니다!")

    # ---------- UI ----------

    def _build(self) -> None:
        self.info = tk.StringVar()
        self.detail = tk.StringVar()
        ttk.Label(
            self, textvariable=self.info,
            font=("", 11, "bold"), padding=8,
        ).pack()
        ttk.Label(
            self, textvariable=self.detail,
            font=("", 14), padding=4,
        ).pack()

        listen = ttk.Frame(self, padding=4)
        listen.pack()
        self._mk(listen, "▶ 원본 듣기", self._orig, 0, 0)
        self._mk(listen, "▶ 검출음 듣기", self._tone, 0, 1)

        fix = ttk.Frame(self, padding=4)
        fix.pack()
        self._mk(fix, "반음 ▲", lambda: self._adj(1), 0, 0)
        self._mk(fix, "반음 ▼", lambda: self._adj(-1), 0, 1)
        self._mk(fix, "옥타브 ▲", lambda: self._adj(12), 1, 0)
        self._mk(fix, "옥타브 ▼", lambda: self._adj(-12), 1, 1)
        self._mk(fix, "음표 교체", self._replace, 2, 0)
        fix.grid_columnconfigure(1, weight=1)

        act = ttk.Frame(self, padding=6)
        act.pack()
        ok = ttk.Button(
            act, text="✔ 맞음 — 다음", width=16,
            command=self._next,
        )
        ok.grid(row=0, column=0, padx=3, ipady=6)
        rm = ttk.Button(
            act, text="🗑 삭제 — 다음", width=16,
            command=self._delete,
        )
        rm.grid(row=0, column=1, padx=3, ipady=6)

    def _mk(self, parent, text, cmd, r, c) -> None:
        b = ttk.Button(
            parent, text=text, width=14, command=cmd,
        )
        b.grid(row=r, column=c, padx=3, pady=2, ipady=4)

    # ---------- 진행 ----------

    def _note(self) -> Note | None:
        if 0 <= self.idx < len(self.queue):
            return self.queue[self.idx]
        return None

    def _show(self) -> None:
        n = self._note()
        if n is None:
            self._finish()
            return
        self.info.set(
            f"의심 음표 {self.idx + 1} / {len(self.queue)}"
        )
        lyric = f"  가사: {n.lyric}" if n.lyric else ""
        self.detail.set(
            f"{n.name}  ({n.start:.2f}s, "
            f"신뢰도 {n.confidence * 100:.0f}%){lyric}"
        )
        self.ctrl.sel = [n]
        self.ctrl.refresh()
        self._scroll_to(n)
        self._orig()  # 도착하면 자동으로 원본 들려주기

    def _scroll_to(self, n: Note) -> None:
        view = self.ctrl.view
        bbox = view.canvas.bbox("all")
        if not bbox or bbox[2] <= 0:
            return
        x = max(0.0, (view.x(n.start) - 120) / bbox[2])
        view.canvas.xview_moveto(min(1.0, x))

    # ---------- 동작 ----------

    def _orig(self) -> None:
        n = self._note()
        if n and self.ctrl.audio_path:
            player.play_segment(
                self.ctrl.audio_path, n.start, n.end
            )

    def _tone(self) -> None:
        n = self._note()
        if n:
            player.play_tone(
                n.midi, max(0.3, min(1.5, n.duration))
            )

    def _adj(self, dsemi: int) -> None:
        n = self._note()
        if n is None:
            return
        self.editor.snapshot()
        self.editor.transpose([n], dsemi)
        self.ctrl._changed()
        self._show_detail_only(n)
        self._tone()  # 바꾼 음 바로 들려주기

    def _replace(self) -> None:
        """신규 음이름(C4/F#5 등)으로 교체."""
        n = self._note()
        if n is None:
            return
        text = simpledialog.askstring(
            "음표 교체",
            f"{n.name} → 새 음표:\n예) C4, F#5, Bb3",
            initialvalue=n.name,
            parent=self,
        )
        if text is None:
            return
        try:
            midi = name_to_midi(text)
        except ValueError as e:
            messagebox.showerror(
                "음표 교체", str(e), parent=self
            )
            return
        self.editor.snapshot()
        self.editor.replace([n], midi)
        self.ctrl._changed()
        self._show_detail_only(n)
        self._tone()

    def _show_detail_only(self, n: Note) -> None:
        lyric = f"  가사: {n.lyric}" if n.lyric else ""
        self.detail.set(
            f"{n.name}  ({n.start:.2f}s, "
            f"신뢰도 {n.confidence * 100:.0f}%){lyric}"
        )

    def _delete(self) -> None:
        n = self._note()
        if n is None:
            return
        self.editor.snapshot()
        self.editor.delete([n])
        self.ctrl.sel = []
        self.ctrl._changed()
        self.queue.pop(self.idx)
        self._show()

    def _next(self) -> None:
        self.idx += 1
        self._show()

    def _finish(self) -> None:
        player.stop()
        messagebox.showinfo(
            "검수 완료",
            "의심 음표 검수가 끝났습니다!\n"
            "프로젝트 저장 후 악보를 확인하세요.",
            parent=self,
        )
        self.destroy()
