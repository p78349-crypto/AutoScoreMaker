"""멀티트랙 믹서 창: 합주 검수 → 편집 → 내보내기."""

import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from models.project import Project
from multitrack.session import Session, Track
from playback import player

log = logging.getLogger(__name__)


class MixerWindow(tk.Toplevel):
    """트랙별 음소거/솔로/편집 + 전체 연주 + 내보내기."""

    def __init__(self, parent, folder: str, main=None):
        super().__init__(parent)
        self.main = main  # MainWindow (편집 연동, 선택)
        self.session = Session(folder)
        self.editing: Track | None = None
        self.title(f"멀티트랙 믹서 — BPM "
                   f"{self.session.bpm:.1f}")
        self.resizable(False, False)
        self._build()

    def _build(self) -> None:
        head = ttk.Frame(self, padding=6)
        head.pack(fill="x")
        ttk.Button(
            head, text="▶ 전체 연주", width=11,
            command=self._play_all,
        ).pack(side="left")
        ttk.Button(
            head, text="■ 정지", width=7,
            command=player.stop,
        ).pack(side="left", padx=3)
        ttk.Button(
            head, text="💾 MIDI 내보내기", width=15,
            command=self._export,
        ).pack(side="left", padx=3)

        body = ttk.Frame(self, padding=(8, 4))
        body.pack(fill="both")
        cols = ("끔", "트랙", "종류", "음표", "", "")
        for c, txt in enumerate(cols):
            ttk.Label(
                body, text=txt, font=("", 9, "bold"),
            ).grid(row=0, column=c, padx=4)
        for r, t in enumerate(self.session.tracks, 1):
            self._row(body, r, t)

        self.status = tk.StringVar(
            value="전체 연주로 확인 → 문제 트랙은 [편집]"
        )
        ttk.Label(
            self, textvariable=self.status,
            padding=(8, 4), foreground="#555",
        ).pack(fill="x")

    def _row(self, body, r: int, t: Track) -> None:
        var = tk.BooleanVar(value=False)

        def toggle():
            t.mute = var.get()

        ttk.Checkbutton(
            body, variable=var, command=toggle,
        ).grid(row=r, column=0)
        ttk.Label(body, text=t.name).grid(
            row=r, column=1, padx=4, sticky="w",
        )
        ttk.Label(body, text=t.kind).grid(
            row=r, column=2, padx=4,
        )
        ttk.Label(
            body, text=str(len(t.notes)),
        ).grid(row=r, column=3, padx=4)
        ttk.Button(
            body, text="▶솔로", width=6,
            command=lambda tr=t: self._solo(tr),
        ).grid(row=r, column=4, padx=2)
        if self.main is not None:
            ttk.Button(
                body, text="편집", width=6,
                command=lambda tr=t: self._edit(tr),
            ).grid(row=r, column=5, padx=2)

    # ---------- 동작 ----------

    def _play_all(self) -> None:
        tracks = [
            (t.kind, t.notes)
            for t in self.session.active()
        ]
        if not tracks:
            return
        dur = player.play_mix(tracks)
        self.status.set(
            f"전체 연주 중... ({dur:.0f}초, ■정지로 중단)"
        )

    def _solo(self, t: Track) -> None:
        player.play_mix([(t.kind, t.notes)])
        self.status.set(f"솔로: {t.name}")

    def _edit(self, t: Track) -> None:
        """메인 창 피아노롤로 트랙 로드."""
        prj = Project(
            source=t.work_dir,
            work_dir=t.work_dir,
            bpm=self.session.bpm,
            notes=t.notes,
        )
        self.main._on_done(prj)
        self.editing = t
        self.status.set(
            f"[{t.name}] 편집 중 — 메인 창에서 수정 후 "
            "믹서의 [편집 적용]"
        )
        self._ensure_apply_btn()

    def _ensure_apply_btn(self) -> None:
        if getattr(self, "_apply_btn", None):
            return
        self._apply_btn = ttk.Button(
            self, text="✔ 편집 적용 (현재 트랙에 반영)",
            command=self._apply_edit,
        )
        self._apply_btn.pack(pady=4)

    def _apply_edit(self) -> None:
        t = self.editing
        if t is None or self.main is None:
            return
        t.notes = self.main.roll.get_notes()
        self.session.save_track(t)
        self.status.set(
            f"[{t.name}] 적용 완료 (음표 {len(t.notes)}개)"
        )

    def _export(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".mid",
            initialfile="song_multi.mid",
            filetypes=[("MIDI", "*.mid")],
            parent=self,
        )
        if not path:
            return
        try:
            out = self.session.export_midi(path)
            self.status.set(f"내보내기 완료: {out}")
        except Exception as e:
            log.exception("내보내기 실패")
            messagebox.showerror(
                "오류", str(e), parent=self,
            )


def open_mixer(win) -> None:
    """MainWindow 훅: 멀티트랙 폴더 선택 → 믹서."""
    folder = filedialog.askdirectory(
        title="멀티트랙 폴더 선택 (tracks.json 위치)",
    )
    if not folder:
        return
    try:
        MixerWindow(win.root, folder, win)
    except Exception as e:
        messagebox.showerror("믹서 오류", str(e))
