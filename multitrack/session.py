"""멀티트랙 세션: tracks.json 로드/저장/내보내기."""

import json
import logging
from pathlib import Path

from models.note import Note
from multitrack import stems
from multitrack.midi_merge import export_multi

log = logging.getLogger(__name__)


class Track:
    """트랙 1개 상태 (음표 + 음소거)."""

    def __init__(
        self, name: str, kind: str,
        work_dir: str, notes: list[Note],
    ):
        self.name = name
        self.kind = kind
        self.work_dir = work_dir
        self.notes = notes
        self.mute = False


class Session:
    """멀티트랙 폴더 세션."""

    def __init__(self, folder: str):
        self.folder = Path(folder)
        meta_path = self.folder / "tracks.json"
        if not meta_path.exists():
            raise RuntimeError(
                "tracks.json 없음 — 멀티트랙 채보를 먼저 "
                "실행하세요 (멀티트랙채보.bat)"
            )
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        self.bpm = float(meta.get("bpm", 120.0))
        self.tracks: list[Track] = []
        for t in meta["tracks"]:
            work = str(self.folder / t["dir"])
            self.tracks.append(Track(
                t["name"], t["kind"], work,
                stems.load_notes(work),
            ))
        log.info(
            "세션 로드: %d트랙, BPM %.1f",
            len(self.tracks), self.bpm,
        )

    def active(self) -> list[Track]:
        return [t for t in self.tracks if not t.mute]

    def save_track(self, track: Track) -> None:
        stems.save_notes(track.work_dir, track.notes)

    def export_midi(self, path: str | None = None) -> str:
        out = path or str(
            self.folder / "song_multi.mid"
        )
        export_multi(
            [
                (t.name, t.kind, t.notes)
                for t in self.active()
            ],
            out, self.bpm,
        )
        return out
