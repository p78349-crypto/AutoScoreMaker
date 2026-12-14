"""헤드리스 채보 CLI (배치 처리용).

사용: python cli.py <음원> [출력폴더]
출력: song.mid, song.musicxml, project.json 등
종료코드 0=성공.
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import pipeline  # noqa: E402
from export.export_midi import export_midi  # noqa: E402
from musicxml.builder import export_musicxml  # noqa: E402
from project import project_manager  # noqa: E402


def run(source: str, work_dir: str | None = None) -> int:
    src = Path(source)
    if not src.exists():
        print(f"error: 파일 없음 {source}")
        return 1
    work = work_dir or str(src.with_suffix("")) + "_score"

    prj = pipeline.analyze(
        str(src), work,
        progress=lambda m: print(f"[{src.name}] {m}"),
    )
    export_midi(prj.notes, prj.midi_path, prj.bpm)
    export_musicxml(
        prj.notes,
        str(Path(work) / "song.musicxml"),
        prj.bpm, prj.beat_offset, src.stem,
    )
    project_manager.save(prj)
    print(
        f"[{src.name}] 완료: 음표 {len(prj.notes)}개, "
        f"BPM {prj.bpm:.1f} → {work}"
    )
    return 0


def main() -> int:
    logging.basicConfig(level=logging.WARNING)
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    out = sys.argv[2] if len(sys.argv) > 2 else None
    try:
        return run(sys.argv[1], out)
    except Exception as e:
        print(f"error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
