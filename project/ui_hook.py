"""프로젝트 열기 UI 훅 — 저장한 작업 이어서 수정."""

import logging
from tkinter import filedialog, messagebox

from project import project_manager

log = logging.getLogger(__name__)


def open_project(win) -> None:
    """project.json 선택 → 노트/BPM 복원 → 편집 재개."""
    if win.busy:
        return
    path = filedialog.askopenfilename(
        title="project.json 선택",
        filetypes=[
            ("프로젝트", "project.json"),
            ("JSON", "*.json"),
        ],
    )
    if not path:
        return
    try:
        prj = project_manager.load(path)
        if not prj.notes:
            messagebox.showwarning(
                "프로젝트", "저장된 음표가 없습니다.",
            )
            return
        win._on_done(prj)
        win.status.set(
            f"프로젝트 열림: 음표 {len(prj.notes)}개, "
            f"BPM {prj.bpm:.1f} — 이어서 수정하세요"
        )
    except Exception as e:
        log.exception("프로젝트 열기 실패")
        messagebox.showerror("열기 오류", str(e))
