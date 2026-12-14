r"""폴더 단위 멀티트랙 채보 실행기.

사용: python -m multitrack.run <스템 폴더>
출력: <폴더>\멀티트랙\song_multi.mid + 스템별 분석 폴더
"""

import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent)
)

from core import audio_loader, engine_runner  # noqa: E402
from multitrack import presets, stems  # noqa: E402
from multitrack.midi_merge import export_multi  # noqa: E402

log = logging.getLogger(__name__)

AUDIO_EXTS = {".wav", ".flac", ".mp3", ".ogg", ".m4a"}


def run(folder: str) -> str:
    """스템 폴더 채보 → 멀티트랙 MIDI 경로 반환."""
    root = Path(folder)
    if not root.is_dir():
        raise RuntimeError(f"폴더 없음: {folder}")
    out_dir = root / "멀티트랙"
    out_dir.mkdir(exist_ok=True)

    found = []
    for f in sorted(root.iterdir()):
        if f.suffix.lower() not in AUDIO_EXTS:
            continue
        kind = presets.classify(f.name)
        if kind:
            found.append((f, kind))
    if not found:
        raise RuntimeError("인식된 스템 없음 (보컬/베이스/드럼/피아노...)")

    bpm = _estimate_bpm(found, out_dir)
    print(f"BPM: {bpm:.1f}")

    tracks = []
    manifest = []
    workers = max(1, min(len(found), os.cpu_count() or 1, 2))

    def transcribe_one(item):
        f, kind = item
        name = presets.label(f.name)
        print(f"[{kind}] {f.name} 채보 중...")
        work = out_dir / name
        notes = stems.transcribe_stem(str(f), str(work), kind)
        print(f"  → {name}: {len(notes)}개")
        return name, kind, notes

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(transcribe_one, item)
            for item in found
        ]
        for future in as_completed(futures):
            name, kind, notes = future.result()
            tracks.append((name, kind, notes))
            manifest.append(
                {"name": name, "kind": kind, "dir": name}
            )

    import json

    with open(
        out_dir / "tracks.json", "w", encoding="utf-8"
    ) as fp:
        json.dump(
            {"bpm": bpm, "tracks": manifest},
            fp, ensure_ascii=False, indent=1,
        )

    out_mid = str(out_dir / "song_multi.mid")
    export_multi(tracks, out_mid, bpm)
    print(f"완료: {out_mid}")
    return out_mid


def _estimate_bpm(found, out_dir: Path) -> float:
    """드럼 스템 우선으로 BPM 추정."""
    ordered = sorted(
        found, key=lambda fk: fk[1] != "drum"
    )
    f, _ = ordered[0]
    wav = str(out_dir / "_tempo.wav")
    audio_loader.load_for_analysis(str(f), wav)
    rhythm = engine_runner.run_tempo(
        wav, str(out_dir / "rhythm.json")
    )
    Path(wav).unlink(missing_ok=True)
    return float(rhythm.get("bpm", 120.0))


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    try:
        run(sys.argv[1])
    except Exception as e:
        print(f"error: {e}")
        sys.exit(1)
