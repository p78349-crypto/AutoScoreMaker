"""Piano Roll 패널: 툴바 + 뷰 + 컨트롤러 조립 위젯."""

from tkinter import messagebox, ttk
from typing import Callable

from models.note import Note
from pianoroll.controller import PianoRollController
from pianoroll.editor import NoteEditor
from pianoroll.view import PianoRollView

HELP = (
    "드래그:이동 | 끝 드래그:길이 | 우클릭:분리 | M:병합 | "
    "Del:삭제 | 더블클릭:가사 | Space:원본듣기 | "
    "Enter:음듣기 | Ctrl+Z:취소"
)


class PianoRollPanel(ttk.Frame):
    """main_window에 붙이는 단일 위젯."""

    def __init__(
        self,
        parent,
        on_change: Callable[[], None] = lambda: None,
    ):
        super().__init__(parent)
        self.editor = NoteEditor()

        bar = ttk.Frame(self, padding=(4, 2))
        bar.pack(fill="x")
        ttk.Button(
            bar, text="줌 +", width=6,
            command=lambda: self.ctrl.zoom(1.25),
        ).pack(side="left")
        ttk.Button(
            bar, text="줌 -", width=6,
            command=lambda: self.ctrl.zoom(0.8),
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="실행취소", width=8,
            command=lambda: self.ctrl._undo(None),
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="▶원본", width=7,
            command=lambda: self.ctrl._play_original(),
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="▶음표", width=7,
            command=lambda: self.ctrl._play_tone(),
        ).pack(side="left")
        self._track_lbl = ttk.Label(
            bar, text="", font=("Malgun Gothic", 9, "bold"),
            foreground="#4F9CF9",
        )
        self._track_lbl.pack(side="left", padx=6)
        ttk.Button(
            bar, text="음표 교체", width=9,
            command=self.replace_selected,
        ).pack(side="left", padx=2)
        ttk.Button(
            bar, text="🔧 자동 보정", width=11,
            command=self._auto_fix,
        ).pack(side="left", padx=6)
        ttk.Button(
            bar, text="🧭 검수 도우미", width=12,
            command=self._open_wizard,
        ).pack(side="left")
        ttk.Label(
            bar, text=HELP, font=("", 8), foreground="#666",
        ).pack(side="left", padx=8)

        self.view = PianoRollView(self)
        self.view.frame.pack(fill="both", expand=True)
        self.ctrl = PianoRollController(
            self.view, self.editor, on_change,
        )
        self.ctrl._panel = self

    def set_audio(self, wav_path: str) -> None:
        """원본(분석용) WAV 경로 지정 (Space 재생용)."""
        self.ctrl.audio_path = wav_path

    def replace_selected(self) -> None:
        """선택 음표를 음이름(C4/F#5 등)으로 교체."""
        if not self.ctrl.sel:
            messagebox.showinfo(
                "음표 교체", "먼저 교체할 음표를 선택하세요."
            )
            return
        from tkinter import simpledialog

        from models.note import name_to_midi

        cur = self.ctrl.sel[0].name
        text = simpledialog.askstring(
            "음표 교체",
            f"새 음표 입력 ({cur}):\n예) C4, F#5, Bb3",
            initialvalue=cur,
            parent=self,
        )
        if text is None:
            return
        try:
            midi = name_to_midi(text)
        except ValueError as e:
            messagebox.showerror("음표 교체", str(e))
            return
        self.editor.snapshot()
        self.editor.replace(self.ctrl.sel, midi)
        self.ctrl._changed()
        self.ctrl._play_tone()

    def _auto_fix(self) -> None:
        """원클릭 수리: 잡음 제거 + 옥타브 보정 (undo 가능)."""
        from reviewer.auto_fix import auto_fix

        if not self.editor.notes:
            return
        notes, report = auto_fix(self.editor.notes)
        self.apply_notes(notes)
        self.ctrl.on_change()
        messagebox.showinfo(
            "자동 보정",
            report + "\n(Ctrl+Z로 되돌릴 수 있습니다)",
        )

    def _open_wizard(self) -> None:
        """의심 음표 하나씩 듣고 버튼으로 고치기."""
        from reviewer.wizard import ReviewWizard

        if not self.editor.notes:
            return
        ReviewWizard(self, self.ctrl)

    def set_track_name(self, name: str) -> None:
        self._track_lbl.configure(text=f"[{name}]" if name and not name.startswith("[") else name)

    def set_notes(self, notes: list[Note]) -> None:
        """분석 결과 로드 (undo 초기화, 범위 재계산)."""
        self.editor.set_notes(notes)
        self.view.fit_range(self.editor.notes)
        self.ctrl.sel = []
        self.ctrl.refresh()

    def apply_notes(self, notes: list[Note]) -> None:
        """undo 가능한 일괄 교체 (양자화 등)."""
        self.editor.snapshot()
        self.editor.notes = list(notes)
        self.ctrl.sel = []
        self.ctrl.refresh()

    def get_notes(self) -> list[Note]:
        return list(self.editor.notes)
