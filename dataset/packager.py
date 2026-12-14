"""dataset.zip 패키지 생성 (설계서 Module K).

구성: manifest.json + 분석 JSON + midi/musicxml/pdf
      + preview.png (Pillow 있을 때)
"""

import json
import logging
import zipfile
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

PACK_FILES = [
    "project.json", "pitch.json", "notes_raw.json",
    "notes_clean.json", "rhythm.json", "lyrics.json",
    "song.mid", "song.musicxml", "song.pdf", "preview.png",
]


def build_package(
    work_dir: str, out_zip: str | None = None
) -> str:
    """작업 폴더를 dataset.zip 으로 패키징. 경로 반환."""
    work = Path(work_dir)
    render_preview(work)
    out = Path(out_zip) if out_zip else work / "dataset.zip"

    manifest = _manifest(work)
    with zipfile.ZipFile(
        out, "w", zipfile.ZIP_DEFLATED
    ) as z:
        z.writestr(
            "manifest.json",
            json.dumps(
                manifest, ensure_ascii=False, indent=1
            ),
        )
        for name in PACK_FILES:
            p = work / name
            if p.exists():
                z.write(p, name)
    log.info("dataset.zip 생성: %s", out)
    return str(out)


def _load(work: Path, name: str) -> dict:
    p = work / name
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _manifest(work: Path) -> dict:
    meta = _load(work, "project.json")
    notes = _load(work, "notes_clean.json").get("notes", [])
    words = _load(work, "lyrics.json").get("words", [])
    return {
        "domain": "music",
        "package_version": 1,
        "created": datetime.now().isoformat(
            timespec="seconds"
        ),
        "source": meta.get("source", ""),
        "bpm": meta.get("bpm", 0),
        "note_count": len(notes),
        "lyric_note_count": sum(
            1 for n in notes if n.get("lyric")
        ),
        "word_count": len(words),
        "files": [
            n for n in PACK_FILES if (work / n).exists()
        ],
    }


def render_preview(
    work: Path, width: int = 800, height: int = 300
) -> bool:
    """notes_clean.json → preview.png (Pillow 없으면 생략)."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    notes = _load(work, "notes_clean.json").get("notes", [])
    if not notes:
        return False

    t_end = max(n["end"] for n in notes)
    midis = [n["midi"] for n in notes]
    lo, hi = min(midis) - 2, max(midis) + 2
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    row_h = height / (hi - lo + 1)
    colors = {
        True: "#2e8b57", False: "#b8860b",
    }
    for n in notes:
        x1 = n["start"] / t_end * (width - 2)
        x2 = max(x1 + 1, n["end"] / t_end * (width - 2))
        y = (hi - n["midi"]) * row_h
        good = n.get("confidence", 0) >= 0.8
        d.rectangle(
            [x1, y, x2, y + max(2, row_h - 1)],
            fill=colors[good],
        )
    img.save(work / "preview.png")
    return True
