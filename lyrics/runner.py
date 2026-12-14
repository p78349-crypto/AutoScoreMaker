"""가사 추출 비동기 실행기 (Tkinter 안전 콜백)."""

import logging
import queue
import threading
from pathlib import Path
from typing import Callable

from lyrics import aligner, transcriber
from models.project import Project

log = logging.getLogger(__name__)


class LyricsRunner:
    """스레드에서 Whisper 실행, after() 폴링으로 UI 통지."""

    def __init__(self, widget):
        self.widget = widget  # .after() 제공 위젯
        self.queue: queue.Queue = queue.Queue()
        self.busy = False

    def run(
        self,
        project: Project,
        on_status: Callable[[str], None],
        on_done: Callable[[int], None],
        on_error: Callable[[str], None],
        language: str | None = None,
    ) -> None:
        if self.busy:
            return
        self.busy = True
        self.cb = (on_status, on_done, on_error)
        threading.Thread(
            target=self._worker, args=(project, language), daemon=True,
        ).start()
        self.widget.after(150, self._poll)

    def _worker(self, project: Project, language: str | None = None) -> None:
        q = self.queue
        try:
            q.put(("msg", "Whisper 가사 추출 중 (수 분 소요)..."))
            words = transcriber.transcribe(
                project.analysis_wav, language=language,
            )
            words_path = str(
                Path(project.work_dir) / "lyrics.json"
            )
            transcriber.save_words(words, words_path)
            q.put(("msg", "가사-음표 정렬 중..."))
            count = aligner.align(project.notes, words)
            q.put(("done", count))
        except Exception as e:
            log.exception("가사 추출 실패")
            q.put(("error", str(e)))

    def _poll(self) -> None:
        on_status, on_done, on_error = self.cb
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "msg":
                    on_status(payload)
                elif kind == "done":
                    self.busy = False
                    on_done(payload)
                    return
                elif kind == "error":
                    self.busy = False
                    on_error(payload)
                    return
        except queue.Empty:
            pass
        if self.busy:
            self.widget.after(150, self._poll)
