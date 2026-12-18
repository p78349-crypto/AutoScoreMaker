"""MusicXML 저장/악보 보기 UI 훅."""

import logging
import os
import re
import shutil
import subprocess
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from core.chords import estimate_chords
from export.export_html import export_score_html
from multitrack.session import Track
from musicxml.builder import export_musicxml
from ui.theme import THEMES, RoundedButton

log = logging.getLogger(__name__)

MUSESCORE = r"C:\Program Files\MuseScore 4\bin\MuseScore4.exe"


def _musescore_exe() -> str | None:
    if Path(MUSESCORE).exists():
        return MUSESCORE
    return shutil.which("MuseScore4")


def _musescore_available() -> bool:
    return _musescore_exe() is not None


def _clean_title(source: str) -> str:
    stem = Path(source).stem or "AutoScoreMaker"
    stem = re.sub(r"_track_\d+$", "", stem)
    stem = re.sub(r"_(?:음악|기타음|기타|피아노|베이스|드럼|음성|보컬|other|guitar|piano|bass|drums|vocal)$", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"\s*\([A-Za-z0-9_-]{6,}(?:_[^)]*)?$", "", stem)
    stem = re.sub(r"_[0-9a-fA-F]{6,}$", "", stem).strip(" _-")
    if not stem:
        stem = "AutoScoreMaker"
    return stem[:41] + "…" if len(stem) > 42 else stem


def _infer_part_name(win, source: str) -> str:
    lbl = getattr(getattr(win, "staff", None), "_track_lbl", None)
    text = lbl.cget("text").strip("[] ") if lbl is not None else ""
    low = f"{text} {Path(source).name}".lower()
    for keys, name in (
        (("기타음", "other", "synth", "신스"), "Synth"),
        (("guitar", "기타"), "Guitar"),
        (("bass", "베이스"), "Bass"),
        (("piano", "피아노"), "Piano"),
        (("drum", "드럼"), "Drums"),
        (("vocal", "보컬", "음성"), "Vocal"),
        (("음악", "music", "inst", "mr"), "Music"),
    ):
        if any(k in low for k in keys):
            return name
    return "Score"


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
            ("웹 악보 (HTML)", "*.html"),
            ("모든 파일", "*.*"),
        ],
    )
    if not path:
        return
    try:
        title = _clean_title(prj.source)
        meter = getattr(getattr(getattr(win, "roll", None), "view", None), "grid_meter", "4/4")
        wav_path = getattr(prj, "analysis_wav", "")
        chords = (
            estimate_chords([wav_path], bpm=prj.bpm or 120.0, meter=meter, offset=prj.beat_offset)
            if wav_path and Path(wav_path).is_file() else None
        )
        if path.lower().endswith(".html"):
            part_name = _infer_part_name(win, prj.source)
            trk = Track(name=title, kind="melodic", work_dir=prj.work_dir, notes=list(prj.notes))
            trk._timbre = part_name.lower()  # type: ignore[attr-defined]
            outs = export_score_html(
                [trk], path, bpm=prj.bpm or 120.0, meter=meter,
                measures_per_page=8, split_files=False, chords=chords,
            )
            win.status.set(f"웹 악보 저장 완료: {path}")
            if outs:
                webbrowser.open(Path(outs[0]).resolve().as_uri())
            return
        export_musicxml(
            prj.notes, path,
            bpm=prj.bpm, offset=prj.beat_offset,
            title=title, part_name=_infer_part_name(win, prj.source),
            meter=meter, chords=chords,
        )
        win.status.set(f"MusicXML 저장 완료: {path}")
        exe = _musescore_exe()
        if exe and messagebox.askyesno(
            "MuseScore", "MuseScore 4로 악보를 열까요?"
        ):
            subprocess.Popen([exe, path])
    except Exception as e:
        log.exception("MusicXML/웹 악보 저장 실패")
        messagebox.showerror("저장 오류", str(e))


def _ask_view_choice(win, has_musescore: bool) -> str | None:
    root = getattr(win, "root", None)
    if root is None:
        return "portrait" if has_musescore else "html"
    result: list[str | None] = [None]
    dlg = tk.Toplevel(root)
    dlg.title("악보 보기 방식")
    dlg.resizable(False, False)
    dlg.transient(root)
    dlg.grab_set()
    colors = THEMES.get(getattr(win, "_theme_name", "다크"), THEMES["다크"])
    dlg.configure(bg=colors["bg"])
    box = ttk.Frame(dlg, padding=14)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="악보를 어떤 형식으로 열까요?").pack(pady=(0, 10))
    row = ttk.Frame(box)
    row.pack()

    def pick(val: str) -> None:
        result[0] = val
        dlg.destroy()

    pdf_state = "normal" if has_musescore else "disabled"
    b1 = RoundedButton(row, text="세로 PDF", width=96, height=30, state=pdf_state, command=lambda: pick("portrait"))
    b1.apply_theme(colors, colors["bg"])
    b1.pack(side="left", padx=4)
    b2 = RoundedButton(row, text="가로 PDF", width=96, height=30, state=pdf_state, command=lambda: pick("landscape"))
    b2.apply_theme(colors, colors["bg"])
    b2.pack(side="left", padx=4)
    b3 = RoundedButton(row, text="웹 악보 (HTML)", width=116, height=30, accent=True, command=lambda: pick("html"))
    b3.apply_theme(colors, colors["bg"])
    b3.pack(side="left", padx=4)
    dlg.update_idletasks()
    x = root.winfo_rootx() + max(0, (root.winfo_width() - dlg.winfo_reqwidth()) // 2)
    y = root.winfo_rooty() + max(0, (root.winfo_height() - dlg.winfo_reqheight()) // 2)
    dlg.geometry(f"+{x}+{y}")
    dlg.wait_window()
    return result[0]


def view_score(win) -> None:
    """악보 보기: 세로/가로 PDF 또는 웹 악보(HTML)로 열기."""
    prj = win.project
    if not prj or not prj.notes:
        return
    choice = _ask_view_choice(win, _musescore_available())
    if not choice:
        return
    if choice == "html":
        title = _clean_title(prj.source)
        meter = getattr(getattr(getattr(win, "roll", None), "view", None), "grid_meter", "4/4")
        wav_path = getattr(prj, "analysis_wav", "")
        chords = (
            estimate_chords([wav_path], bpm=prj.bpm or 120.0, meter=meter, offset=prj.beat_offset)
            if wav_path and Path(wav_path).is_file() else None
        )
        part_name = _infer_part_name(win, prj.source)
        out_path = Path(prj.work_dir) / "score_preview.html"
        trk = Track(name=title, kind="melodic", work_dir=prj.work_dir, notes=list(prj.notes))
        trk._timbre = part_name.lower()  # type: ignore[attr-defined]
        outs = export_score_html(
            [trk], str(out_path), bpm=prj.bpm or 120.0, meter=meter,
            measures_per_page=8, split_files=False, chords=chords,
        )
        if outs:
            webbrowser.open(Path(outs[0]).resolve().as_uri())
            win.status.set(f"웹 악보 열림: {outs[0]}")
        return
    win.btn_view.configure(state="disabled")
    win.status.set("악보 PDF 변환 중 (MuseScore)...")
    threading.Thread(
        target=_render_worker, args=(win, choice == "landscape"), daemon=True,
    ).start()


def _render_worker(win, landscape: bool = False) -> None:
    prj = win.project
    try:
        work = Path(prj.work_dir)
        xml = str(work / "song.musicxml")
        pdf = str(work / "song.pdf")
        title = _clean_title(prj.source)
        meter = getattr(getattr(getattr(win, "roll", None), "view", None), "grid_meter", "4/4")
        wav_path = getattr(prj, "analysis_wav", "")
        chords = (
            estimate_chords([wav_path], bpm=prj.bpm or 120.0, meter=meter, offset=prj.beat_offset)
            if wav_path and Path(wav_path).is_file() else None
        )
        export_musicxml(
            prj.notes, xml,
            bpm=prj.bpm, offset=prj.beat_offset,
            title=title, landscape=landscape,
            part_name=_infer_part_name(win, prj.source),
            meter=meter, chords=chords,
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
