"""project.json 저장/로드."""

import json
import logging
from datetime import datetime
from pathlib import Path

from models.note import Note
from models.project import Project

log = logging.getLogger(__name__)

VERSION = 1


def source_signature(source: str) -> str:
    path = Path(source)
    try:
        stat = path.stat()
        return f"{stat.st_size}:{stat.st_mtime_ns}"
    except OSError:
        return ""


def save(project: Project) -> str:
    """project.json + notes_clean.json 저장. 경로 반환."""
    work = Path(project.work_dir)
    work.mkdir(parents=True, exist_ok=True)

    notes_path = project.notes_clean_json
    with open(notes_path, "w", encoding="utf-8") as f:
        json.dump(
            {"notes": [n.to_dict() for n in project.notes]},
            f, ensure_ascii=False, indent=1,
        )

    meta = {
        "version": VERSION,
        "source": project.source,
        "source_signature": source_signature(project.source),
        "sample_rate": project.sample_rate,
        "bpm": project.bpm,
        "beat_offset": project.beat_offset,
        "reviewed_sections": project.reviewed_sections,
        "created": datetime.now().isoformat(timespec="seconds"),
        "files": {
            "analysis": "analysis.wav",
            "pitch": "pitch.json",
            "notes_raw": "notes_raw.json",
            "notes_clean": "notes_clean.json",
            "rhythm": "rhythm.json",
            "midi": "song.mid",
        },
    }
    path = work / "project.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    log.info("프로젝트 저장: %s", path)
    return str(path)


def load(path: str) -> Project:
    """project.json 로드."""
    p = Path(path)
    with open(p, encoding="utf-8") as f:
        meta = json.load(f)
    project = Project(
        source=meta.get("source", ""),
        work_dir=str(p.parent),
        sample_rate=meta.get("sample_rate", 16000),
        bpm=meta.get("bpm", 120.0),
        beat_offset=meta.get("beat_offset", 0.0),
        reviewed_sections=list(meta.get("reviewed_sections", [])),
    )
    notes_file = Path(project.notes_clean_json)
    if notes_file.exists():
        with open(notes_file, encoding="utf-8") as f:
            data = json.load(f)
        project.notes = [
            Note.from_dict(d) for d in data.get("notes", [])
        ]
    return project
