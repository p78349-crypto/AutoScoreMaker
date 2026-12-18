"""AutoScoreMaker 메인 윈도우 (V0.2 — 3단 워드·엑셀 리뉴얼)."""

import json
import logging
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from core import confidence, pipeline
from dataset.ui_hook import save_dataset
from export.export_midi import export_midi
from lyrics.runner import LyricsRunner
from models.project import Project
from multitrack.mixer import open_mixer
from musicxml.ui_hook import save_musicxml, view_score
from pianoroll.panel import PianoRollPanel
from project import project_manager
from project.ui_hook import open_project
from rhythm.ui_hook import quantize_notes
from staffview.panel import StaffPanel
from ui.ensemble_panel import EnsemblePanel
from ui.i18n import SUPPORTED_LANGUAGES, get_lang, set_lang, t as tr
from ui.theme import THEMES, RoundedButton, apply_ttk_theme

log = logging.getLogger(__name__)
SETTINGS_FILE = (
    Path(sys.executable).resolve().parent / "settings.json"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent / "settings.json"
)

AUDIO_TYPES = [
    ("음원 파일", "*.wav *.flac *.ogg *.mp3 *.m4a"),
    ("모든 파일", "*.*"),
]


class MainWindow:
    """V0.2: 3단 메뉴 · 악기별 합주 · 5종 테마 · 15개국어."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.project: Project | None = None
        self.queue: queue.Queue = queue.Queue()
        self.busy = False
        self.lyrics = LyricsRunner(root)
        self._theme_name = "다크"
        self._is_fullscreen = False
        self._all_buttons: list[RoundedButton] = []
        self._nav_buttons: dict[str, RoundedButton] = {}
        self._sub_bars: dict[str, ttk.Frame] = {}
        self._active_section = "score"
        self._engine_mode = "lite"
        self._ab_win = None
        self._syncing_from_ab = False

        self._load_settings()
        root.title(tr("title"))
        root.geometry("940x680")
        root.minsize(800, 600)
        root.bind("<F11>", lambda _e: self._toggle_fullscreen())
        root.bind("<Escape>", lambda _e: self._exit_fullscreen())

        self._build()
        self._apply_theme(self._theme_name)
        self._apply_language()
        self._switch_section("score")

    def _btn(self, bar, text, cmd, on=True, accent=False, width=104):
        state = "normal" if on else "disabled"
        b = RoundedButton(bar, text=text, command=cmd, state=state, accent=accent, width=width, height=28)
        b.pack(side="left", padx=3)
        self._all_buttons.append(b)
        return b

    def _build(self) -> None:
        # 1단: 상단 메인 메뉴 + 우측 언어/테마/전체화면
        nav = ttk.Frame(self.root, padding=(8, 6, 8, 2))
        nav.pack(fill="x")
        for key, lbl_key in (
            ("dash", "nav_dash"), ("score", "nav_score"),
            ("ensemble", "nav_ensemble"), ("export", "nav_export"),
        ):
            nb = RoundedButton(nav, text=tr(lbl_key), width=116, height=30,
                               command=lambda k=key: self._switch_section(k))
            nb.pack(side="left", padx=(0, 6))
            self._nav_buttons[key] = nb
            self._all_buttons.append(nb)

        self.theme_menu = tk.Menu(self.root, tearoff=0)
        self.btn_theme = RoundedButton(nav, text=f"{tr('theme_btn')} ▾", width=96, height=30, menu=self.theme_menu)
        self.btn_theme.pack(side="right", padx=(4, 0))
        self._all_buttons.append(self.btn_theme)

        self.lang_menu = tk.Menu(self.root, tearoff=0)
        for code, name in SUPPORTED_LANGUAGES:
            self.lang_menu.add_command(label=name, command=lambda c=code: self._select_language(c))
        self.btn_lang = RoundedButton(nav, text="한국어 ▾", width=108, height=30, menu=self.lang_menu)
        self.btn_lang.pack(side="right", padx=(4, 4))
        self._all_buttons.append(self.btn_lang)

        self.btn_fs = RoundedButton(nav, text=tr("btn_fs"), width=108, height=30, command=self._toggle_fullscreen)
        self.btn_fs.pack(side="right", padx=(4, 4))
        self._all_buttons.append(self.btn_fs)

        self.btn_help = RoundedButton(nav, text=tr("btn_help"), width=78, height=30, command=self._show_help)
        self.btn_help.pack(side="right", padx=(4, 4))
        self._all_buttons.append(self.btn_help)

        # 2단: 섹션별 하위 액션 바
        sub_host = ttk.Frame(self.root, padding=(8, 2, 8, 4))
        sub_host.pack(fill="x")
        for sec in ("dash", "score", "ensemble", "export"):
            self._sub_bars[sec] = ttk.Frame(sub_host)

        b_sc = self._sub_bars["score"]
        self.btn_open = self._btn(b_sc, tr("btn_open"), self.open_audio, on=True, accent=True, width=96)
        self.btn_new = self._btn(b_sc, tr("btn_new"), self.new_score, on=True, width=82)
        self.btn_proj = self._btn(b_sc, tr("btn_proj"), lambda: open_project(self), on=True, width=104)
        self.btn_quant = self._btn(b_sc, tr("btn_quant"), lambda: quantize_notes(self), on=False, width=96)
        self.btn_lyrics = self._btn(b_sc, tr("btn_lyrics"), self.extract_lyrics, on=False, width=92)
        self.btn_ab_review = self._btn(
            b_sc, tr("btn_ab_review"), self.open_ab_review, on=False, width=92
        )
        self.btn_engine = self._btn(
            b_sc, self._engine_btn_label(), self._toggle_engine_mode, on=True, width=108
        )
        self.btn_engine.set_active(self._engine_mode == "ai")

        b_en = self._sub_bars["ensemble"]
        self.btn_mix = self._btn(b_en, tr("btn_mix"), lambda: open_mixer(self), on=True, accent=True, width=96)
        self.btn_view = self._btn(b_en, tr("btn_view"), lambda: view_score(self), on=False, width=92)

        b_ex = self._sub_bars["export"]
        self.btn_midi = self._btn(b_ex, tr("btn_midi"), self.save_midi, on=False, accent=True, width=92)
        self.btn_xml = self._btn(b_ex, tr("btn_xml"), lambda: save_musicxml(self), on=False, width=92)
        self.btn_ds = self._btn(b_ex, tr("btn_ds"), lambda: save_dataset(self), on=False, width=88)
        self.btn_save = self._btn(b_ex, tr("btn_save"), self.save_project, on=False, width=104)

        b_da = self._sub_bars["dash"]
        self.btn_dash_open = self._btn(b_da, tr("btn_open"), self.open_audio, on=True, accent=True, width=96)
        self.btn_dash_new = self._btn(b_da, tr("btn_new"), self.new_score, on=True, width=82)
        self.btn_dash_proj = self._btn(b_da, tr("btn_proj"), lambda: open_project(self), on=True, width=104)

        self.status = tk.StringVar(value=tr("status_init"))
        ttk.Label(self.root, textvariable=self.status, padding=(10, 2)).pack(fill="x")

        # 3단: 본문 카드 (대시보드 / 노트북)
        self.dash_frame = ttk.Frame(self.root, padding=10)
        self.dash_text = tk.Text(self.dash_frame, wrap="word", font=("Malgun Gothic", 10))
        self.dash_text.pack(fill="both", expand=True)

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=4)
        tab_list = ttk.Frame(self.notebook)
        self.notebook.add(tab_list, text=tr("tab_list"))
        self.roll = PianoRollPanel(self.notebook, on_change=self._on_edited)
        self.notebook.add(self.roll, text=tr("tab_roll"))
        self.staff = StaffPanel(self.notebook, self.roll.ctrl)
        self.notebook.add(self.staff, text=tr("tab_staff"))
        self.ensemble = EnsemblePanel(self.notebook, self)
        self.notebook.add(self.ensemble, text=tr("tab_ensemble"))
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed, add="+")

        cols = ("no", "start", "dur", "note", "conf", "lyric")
        tree = ttk.Treeview(tab_list, columns=cols, show="headings")
        heads = {
            "no": ("#", 40), "start": ("시작(s)", 80),
            "dur": ("길이(s)", 80), "note": ("음", 70),
            "conf": ("신뢰도", 80), "lyric": ("가사", 100),
        }
        for c in cols:
            text, width = heads[c]
            tree.heading(c, text=text)
            tree.column(c, width=width, anchor="center")
        sb = ttk.Scrollbar(
            tab_list, orient="vertical", command=tree.yview,
        )
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True, padx=6, pady=4)
        for g in ("green", "yellow", "red"):
            tree.tag_configure(
                g, foreground=confidence.grade_color(
                    {"green": 1.0, "yellow": 0.6, "red": 0.1}[g]
                ),
            )
        self.tree = tree

    def _switch_section(self, key: str) -> None:
        self._active_section = key
        for k, btn in self._nav_buttons.items():
            btn.set_active(k == key)
        for k, bar in self._sub_bars.items():
            bar.pack_forget()
        self._sub_bars[key].pack(fill="x")
        if key == "dash":
            self.notebook.pack_forget()
            self.dash_frame.pack(fill="both", expand=True, padx=8, pady=4)
            self._update_dashboard()
        else:
            self.dash_frame.pack_forget()
            if not self.notebook.winfo_ismapped():
                self.notebook.pack(fill="both", expand=True, padx=8, pady=4)
            if key == "ensemble":
                self.notebook.select(3)
                self.ensemble.canvas.focus_set()

    def _on_tab_changed(self, _event=None) -> None:
        selected = self.notebook.select()
        if selected == str(self.roll):
            self.roll.meter_var.set(self.roll.view.grid_meter)
            self.roll.bpm_var.set(int(round(self.roll.view.grid_bpm or 120.0)))
            self.roll.view.canvas.focus_set()
        elif selected == str(self.staff):
            self.staff.meter_var.set(self.roll.view.grid_meter)
            self.staff.bpm_var.set(int(round(self.roll.view.grid_bpm or 120.0)))
            self.staff.canvas.focus_set()
        elif selected == str(self.ensemble):
            self.ensemble.canvas.focus_set()

    def _update_dashboard(self) -> None:
        info = [
            "■ AutoScoreMaker v0.3 상태 요약",
            f"  - 현재 프로젝트: {self.project.audio_path if self.project else '(없음)'}",
            f"  - 검출 음표 수: {len(self.project.notes) if self.project else 0}개",
            "",
            "■ 주요 기능 안내",
            "  - [채보 · 편집]: 음원 분석, 피아노롤/오선보 편집, 가사 추출",
            "  - [악기별 합주]: 악기 트랙을 보고 음소거(M)/솔로(S)로 미디 또는 원음 연주",
            "  - [내보내기 · 가사]: MIDI, MusicXML, 데이터셋, 프로젝트 저장",
        ]
        self.dash_text.configure(state="normal")
        self.dash_text.delete("1.0", tk.END)
        self.dash_text.insert("1.0", "\n".join(info))
        self.dash_text.configure(state="disabled")

    def _show_help(self) -> None:
        c = THEMES.get(self._theme_name, THEMES["다크"])
        dlg = tk.Toplevel(self.root)
        dlg.title(tr("help_title"))
        dlg.geometry("620x440")
        dlg.configure(bg=c["bg"])
        txt = tk.Text(
            dlg, wrap="word", font=("Malgun Gothic", 10),
            bg=c["input"], fg=c["fg"], padx=12, pady=12, relief="flat",
        )
        txt.insert("1.0", tr("help_body"))
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True, padx=12, pady=12)

    def _toggle_fullscreen(self) -> None:
        self._is_fullscreen = not self._is_fullscreen
        self.root.attributes("-fullscreen", self._is_fullscreen)

    def _exit_fullscreen(self) -> None:
        if self._is_fullscreen:
            self._is_fullscreen = False
            self.root.attributes("-fullscreen", False)

    def _load_settings(self) -> None:
        if not SETTINGS_FILE.is_file():
            return
        try:
            d = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                if d.get("language"):
                    set_lang(str(d["language"]))
                if d.get("theme") in THEMES:
                    self._theme_name = str(d["theme"])
                if d.get("engine_mode") in ("lite", "ai"):
                    self._engine_mode = str(d["engine_mode"])
        except (OSError, ValueError):
            log.exception("설정 불러오기 실패")

    def _save_settings(self) -> bool:
        try:
            data = {}
            if SETTINGS_FILE.is_file():
                data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("설정 파일 형식이 올바르지 않습니다.")
            data.update({
                "language": get_lang(),
                "theme": self._theme_name,
                "engine_mode": self._engine_mode,
            })
            SETTINGS_FILE.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except (OSError, ValueError) as exc:
            log.exception("설정 저장 실패")
            messagebox.showerror("설정 저장 실패", str(exc), parent=self.root)
            return False
        return True

    def _rebuild_theme_menu(self) -> None:
        self.theme_menu.delete(0, tk.END)
        for name in THEMES:
            lbl = f"✓ {name}" if name == self._theme_name else name
            self.theme_menu.add_command(label=lbl, command=lambda n=name: self._select_theme(n))

    def _select_theme(self, name: str) -> None:
        if name in THEMES:
            self._theme_name = name
            self._apply_theme(name)
            self._save_settings()

    def _apply_theme(self, name: str) -> None:
        colors = apply_ttk_theme(self.root, name)
        for btn in self._all_buttons:
            btn.apply_theme(colors, colors["bg"])
        self.dash_text.configure(bg=colors["input"], fg=colors["fg"], relief="flat")
        self.ensemble.apply_theme(colors)
        self._rebuild_theme_menu()

    def _select_language(self, code: str) -> None:
        set_lang(code)
        self._apply_language()
        self._save_settings()

    def _apply_language(self) -> None:
        self.root.title(tr("title"))
        for k, lk in (("dash", "nav_dash"), ("score", "nav_score"), ("ensemble", "nav_ensemble"), ("export", "nav_export")):
            self._nav_buttons[k].config(text=tr(lk))
        self.btn_theme.config(text=f"{tr('theme_btn')} ▾")
        cur_lang_name = next((n for c, n in SUPPORTED_LANGUAGES if c == get_lang()), "한국어")
        self.btn_lang.config(text=f"{cur_lang_name} ▾")
        self.btn_fs.config(text=tr("btn_fs"))
        self.btn_help.config(text=tr("btn_help"))
        self.btn_open.config(text=tr("btn_open"))
        self.btn_new.config(text=tr("btn_new"))
        self.btn_proj.config(text=tr("btn_proj"))
        self.btn_dash_open.config(text=tr("btn_open"))
        self.btn_dash_new.config(text=tr("btn_new"))
        self.btn_dash_proj.config(text=tr("btn_proj"))
        self.btn_quant.config(text=tr("btn_quant"))
        self.btn_lyrics.config(text=tr("btn_lyrics"))
        self.btn_ab_review.config(text=tr("btn_ab_review"))
        self.btn_mix.config(text=tr("btn_mix"))
        self.btn_midi.config(text=tr("btn_midi"))
        self.btn_xml.config(text=tr("btn_xml"))
        self.btn_ds.config(text=tr("btn_ds"))
        self.btn_view.config(text=tr("btn_view"))
        self.btn_save.config(text=tr("btn_save"))
        for col, key in (
            ("start", "col_start"), ("dur", "col_dur"),
            ("note", "col_note"), ("conf", "col_conf"), ("lyric", "col_lyric"),
        ):
            self.tree.heading(col, text=tr(key))
        for i, tk_key in enumerate(("tab_list", "tab_roll", "tab_staff", "tab_ensemble")):
            self.notebook.tab(i, text=tr(tk_key))
        self.ensemble.apply_language()
        if self.project is None:
            self.status.set(tr("status_init"))

    # ---------- 동작 ----------

    def new_score(self) -> None:
        """음원 없이 빈 악보(작곡용 프로젝트) 새로 시작."""
        from datetime import datetime

        if self.busy:
            return
        work = (
            Path(__file__).resolve().parent.parent
            / "projects" / f"score_{datetime.now():%Y%m%d_%H%M%S}"
        )
        work.mkdir(parents=True, exist_ok=True)
        prj = Project(source="New Score", work_dir=str(work), bpm=120.0, notes=[])
        self._on_done(prj)
        self._switch_section("score")
        self.notebook.select(1)
        self.roll.view.canvas.focus_set()
        self.status.set("새 악보 준비 완료 — 피아노롤 빈 곳을 더블클릭해 음표를 추가하세요")

    def open_audio(self) -> None:
        if self.busy:
            return
        path = filedialog.askopenfilename(filetypes=AUDIO_TYPES)
        if not path:
            return
        work = str(Path(path).with_suffix("")) + "_score"
        self.busy = True
        self.btn_open.configure(state="disabled")
        self.btn_midi.configure(state="disabled")
        threading.Thread(
            target=self._analyze_worker, args=(path, work),
            daemon=True,
        ).start()
        self.root.after(100, self._poll)

    def _engine_btn_label(self) -> str:
        return "☑ 정밀 AI" if self._engine_mode == "ai" else "☐ 정밀 AI"

    def _toggle_engine_mode(self) -> None:
        from core import ai_transcriber

        self._engine_mode = "ai" if self._engine_mode == "lite" else "lite"
        self.btn_engine.config(text=self._engine_btn_label())
        self.btn_engine.set_active(self._engine_mode == "ai")
        if self._ab_win is not None:
            try:
                if self._ab_win.win.winfo_exists():
                    self._ab_win.engine_mode = self._engine_mode
            except tk.TclError:
                self._ab_win = None
        self._save_settings()
        if self._engine_mode == "ai":
            st = ai_transcriber.get_engine_status()
            if st["any_ai_ready"]:
                self.status.set(f"정밀 AI 채보 활성 (GPU {st['gpu_count']}대 감지)")
            else:
                self.status.set("정밀 AI 선택됨 (모델 미설치 시 저사양 Rust 엔진 자동 사용)")
        else:
            self.status.set("저사양(Lite) Rust 엔진 모드")

    def _analyze_worker(self, path: str, work: str) -> None:
        try:
            prj = pipeline.analyze(
                path, work,
                progress=lambda m: self.queue.put(("msg", m)),
                engine_mode=self._engine_mode,
            )
            project_manager.save(prj)
            self.queue.put(("done", prj))
        except Exception as e:  # UI 스레드로 전달
            log.exception("분석 실패")
            self.queue.put(("error", str(e)))

    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "msg":
                    self.status.set(payload)
                elif kind == "done":
                    self._on_done(payload)
                    return
                elif kind == "error":
                    self._on_error(payload)
                    return
        except queue.Empty:
            pass
        if self.busy:
            self.root.after(100, self._poll)

    def _on_done(self, prj: Project) -> None:
        self.busy = False
        self.project = prj
        self.btn_open.configure(state="normal")
        self.btn_midi.configure(state="normal")
        self.btn_save.configure(state="normal")
        self.btn_quant.configure(state="normal")
        self.btn_lyrics.configure(state="normal")
        self.btn_ab_review.configure(state="normal")
        self.btn_xml.configure(state="normal")
        self.btn_ds.configure(state="normal")
        self.btn_view.configure(state="normal")
        self._show_notes()
        self.roll.view.set_grid(prj.bpm, prj.beat_offset)
        self.roll.set_audio(prj.analysis_wav)
        self.roll.set_notes(prj.notes)
        self.staff.refresh()
        if not self.ensemble._suppress_reset:
            tname = Path(prj.source).stem[:22] if prj.source else "Main"
            self.staff.set_track_name(tname)
            self.roll.set_track_name(tname)
        self.ensemble.set_single_project(prj)

    def _on_edited(self) -> None:
        """피아노롤 편집 반영: 목록 갱신 + 저장 안내."""
        if not self.project:
            return
        self.project.notes = self.roll.get_notes()
        if self.roll.view.grid_bpm > 0:
            self.project.bpm = self.roll.view.grid_bpm
        self._show_notes()
        self.staff.refresh()
        self.ensemble.sync_edited_project(self.project)
        if not self._syncing_from_ab and self._ab_win is not None:
            try:
                if self._ab_win.win.winfo_exists():
                    self._ab_win.sync_notes(self.project.notes)
            except tk.TclError:
                self._ab_win = None
        self.status.set(
            f"수정됨 (음표 {len(self.project.notes)}개)"
            " — 프로젝트 저장 필요"
        )

    def _on_error(self, msg: str) -> None:
        self.busy = False
        self.btn_open.configure(state="normal")
        self.status.set("오류 발생")
        messagebox.showerror("분석 오류", msg)

    def _show_notes(self) -> None:
        self.tree.delete(*self.tree.get_children())
        if not self.project:
            return
        for i, n in enumerate(self.project.notes, 1):
            tag = confidence.grade(n.confidence)
            self.tree.insert(
                "", "end", tags=(tag,),
                values=(
                    i, f"{n.start:.2f}", f"{n.duration:.2f}",
                    n.name, f"{n.confidence * 100:.0f}%",
                    n.lyric,
                ),
            )

    def save_project(self) -> None:
        if not self.project:
            return
        try:
            path = project_manager.save(self.project)
            self.status.set(f"프로젝트 저장 완료: {path}")
        except Exception as e:
            log.exception("프로젝트 저장 실패")
            messagebox.showerror("저장 오류", str(e))

    def _ask_lyrics_language(self) -> str | None | bool:
        choices: list[tuple[str, str | None]] = [("자동 감지 (Auto)", None)]
        for code, name in SUPPORTED_LANGUAGES:
            w_code = "zh" if code.startswith("zh") else code
            choices.append((f"{name} ({code})", w_code))
        res: list[str | None | bool] = [False]
        dlg = tk.Toplevel(self.root)
        dlg.title("가사 추출 언어")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()
        colors = THEMES.get(self._theme_name, THEMES["다크"])
        dlg.configure(bg=colors["bg"])
        box = ttk.Frame(dlg, padding=14)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="노래의 가사 언어를 선택하세요:").pack(pady=(0, 8))
        var = tk.StringVar(value=choices[0][0])
        cb = ttk.Combobox(box, textvariable=var, values=[c[0] for c in choices], state="readonly", width=24)
        cb.pack(pady=(0, 10))

        def start() -> None:
            sel = var.get()
            res[0] = next((code for lbl, code in choices if lbl == sel), None)
            dlg.destroy()

        btn = RoundedButton(box, text="추출 시작", width=104, height=30, accent=True, command=start)
        btn.apply_theme(colors, colors["bg"])
        btn.pack()
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - dlg.winfo_reqwidth()) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - dlg.winfo_reqheight()) // 2)
        dlg.geometry(f"+{x}+{y}")
        dlg.wait_window()
        return res[0]

    def extract_lyrics(self) -> None:
        """Whisper 가사 추출 → 음표 정렬 (비동기)."""
        if not self.project:
            return
        lang = self._ask_lyrics_language()
        if lang is False:
            return
        self.btn_lyrics.configure(state="disabled")
        self.lyrics.run(
            self.project,
            on_status=self.status.set,
            on_done=self._on_lyrics_done,
            on_error=self._on_lyrics_error,
            language=lang,  # type: ignore[arg-type]
        )

    def _on_lyrics_done(self, count: int) -> None:
        self.btn_lyrics.configure(state="normal")
        if self.project:
            self.project.notes = self.roll.get_notes()
            self.ensemble.sync_edited_project(self.project)
        self._show_notes()
        self.roll.ctrl.refresh()
        self.staff.refresh()
        self.status.set(
            f"가사 정렬 완료: 음표 {count}개 — 프로젝트 저장 필요"
        )

    def _on_lyrics_error(self, msg: str) -> None:
        self.btn_lyrics.configure(state="normal")
        self.status.set("가사 추출 실패")
        messagebox.showerror("가사 오류", msg)

    def open_ab_review(self) -> None:
        if not self.project:
            return
        if self._ab_win is not None:
            try:
                if self._ab_win.win.winfo_exists():
                    self._ab_win.win.deiconify()
                    self._ab_win.win.lift()
                    self._ab_win.win.focus_force()
                    return
            except tk.TclError:
                self._ab_win = None
        from ab_review import open_ab_review_window
        from playback import player

        player.stop()
        if hasattr(self, "ensemble"):
            self.ensemble.stop()
        self._ab_win = open_ab_review_window(
            self.root,
            Path(self.project.analysis_wav),
            self.project.notes,
            on_notes_changed=self._on_ab_notes_changed,
            reviewed_sections=self.project.reviewed_sections,
            on_sections_changed=self._on_ab_sections_changed,
            engine_mode=self._engine_mode,
            source_name=self.project.source,
        )

    def _on_ab_notes_changed(self) -> None:
        self._syncing_from_ab = True
        try:
            if self.project:
                self.roll.editor.notes = list(self.project.notes)
                self.roll.ctrl.sel = []
            self._on_edited()
            self.roll.ctrl.refresh()
        finally:
            self._syncing_from_ab = False

    def _on_ab_sections_changed(self, sections: list[dict]) -> None:
        if self.project:
            self.project.reviewed_sections = sections

    def save_midi(self) -> None:
        if not self.project or not self.project.notes:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".mid",
            initialfile="song.mid",
            filetypes=[("MIDI 파일", "*.mid")],
        )
        if not path:
            return
        try:
            export_midi(
                self.project.notes, path, self.project.bpm,
            )
            self.status.set(f"MIDI 저장 완료: {path}")
        except Exception as e:
            log.exception("MIDI 저장 실패")
            messagebox.showerror("저장 오류", str(e))


def run() -> None:
    root = tk.Tk()
    MainWindow(root)
    root.mainloop()
