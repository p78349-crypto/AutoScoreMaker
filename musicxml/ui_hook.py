"""MusicXML 저장/악보 보기 UI 훅."""

import logging
import os
import shutil
import subprocess
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

from musicxml.builder import export_musicxml

log = logging.getLogger(__name__)

MUSESCORE = r"C:\Program Files\MuseScore 4\bin\MuseScore4.exe"


def _musescore_available() -> bool:
    return (
        Path(MUSESCORE).exists()
        or shutil.which("MuseScore4") is not None
    )


def save_musicxml(win) -> None:
    """MainWindow에서 호출: 파일 대화상자 → 저장."""
    prj = win.project
    if not prj or not prj.notes:
        return
    path = filedialog.asksaveasfilename(
        defaultextension=".musicxml",
        initialfile="song.musicxml",
        filetypes=[
            ("MusicXML", "*.musicxml *.xml"),
            ("모든 파일", "*.*"),
        ],
    )
    if not path:
        return
    try:
        title = Path(prj.source).stem or "AutoScoreMaker"
        export_musicxml(
            prj.notes, path,
            bpm=prj.bpm, offset=prj.beat_offset,
            title=title,
        )
        win.status.set(f"MusicXML 저장 완료: {path}")
        if _musescore_available() and messagebox.askyesno(
            "MuseScore", "MuseScore로 악보를 열까요?"
        ):
            os.startfile(path)
    except Exception as e:
        log.exception("MusicXML 저장 실패")
        messagebox.showerror("저장 오류", str(e))


def view_score(win) -> None:
    """악보 보기: MusicXML→PDF 변환 후 열기 (비동기)."""
    prj = win.project
    if not prj or not prj.notes:
        return
    if not _musescore_available():
        messagebox.showinfo(
            "MuseScore",
            "악보 보기는 MuseScore 4 설치가 필요합니다.\n"
            "winget install Musescore.Musescore",
        )
        return
    win.btn_view.configure(state="disabled")
    win.status.set("악보 PDF 변환 중 (MuseScore)...")
    threading.Thread(
        target=_render_worker, args=(win,), daemon=True,
    ).start()


def _render_worker(win) -> None:
    prj = win.project
    try:
        work = Path(prj.work_dir)
        xml = str(work / "song.musicxml")
        pdf = str(work / "song.pdf")
        title = Path(prj.source).stem or "AutoScoreMaker"
        export_musicxml(
            prj.notes, xml,
            bpm=prj.bpm, offset=prj.beat_offset,
            title=title,
        )
        r = subprocess.run(
            [MUSESCORE, "-f", "-o", pdf, xml],
            capture_output=True,
            creationflags=getattr(
                subprocess, "CREATE_NO_WINDOW", 0
            ),
        )
        if r.returncode != 0 or not Path(pdf).exists():
            raise RuntimeError(
                f"MuseScore 변환 실패 (코드 {r.returncode})"
            )
        os.startfile(pdf)
        win.root.after(0, _view_done, win, pdf)
    except Exception as e:
        log.exception("악보 보기 실패")
        win.root.after(0, _view_fail, win, str(e))


def _view_done(win, pdf: str) -> None:
    win.btn_view.configure(state="normal")
    win.status.set(f"악보 열림: {pdf}")


def _view_fail(win, msg: str) -> None:
    win.btn_view.configure(state="normal")
    win.status.set("악보 변환 실패")
    messagebox.showerror("악보 오류", msg)
