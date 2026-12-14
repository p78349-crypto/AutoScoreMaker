"""데이터셋 패키지 UI 훅."""

import logging
from tkinter import filedialog, messagebox

from dataset.packager import build_package

log = logging.getLogger(__name__)


def save_dataset(win) -> None:
    """MainWindow에서 호출: dataset.zip 저장."""
    prj = win.project
    if not prj or not prj.work_dir:
        return
    path = filedialog.asksaveasfilename(
        defaultextension=".zip",
        initialfile="dataset.zip",
        filetypes=[("ZIP", "*.zip")],
    )
    if not path:
        return
    try:
        out = build_package(prj.work_dir, path)
        win.status.set(f"데이터셋 패키지 완료: {out}")
    except Exception as e:
        log.exception("데이터셋 패키지 실패")
        messagebox.showerror("패키지 오류", str(e))
