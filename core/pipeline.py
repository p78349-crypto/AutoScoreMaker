"""분석 파이프라인: 로드 → F0 → Boundary → 정제."""

import logging
from pathlib import Path
from typing import Callable

from core import audio_loader, engine_runner, note_refiner
from models.project import Project

log = logging.getLogger(__name__)

ProgressCb = Callable[[str], None]


def analyze(
    source: str,
    work_dir: str,
    progress: ProgressCb = lambda msg: None,
) -> Project:
    """음원 전체 분석. 완료된 Project 반환."""
    project = Project(source=source, work_dir=work_dir)
    Path(work_dir).mkdir(parents=True, exist_ok=True)

    progress("오디오 변환 중 (모노 16kHz)...")
    audio_loader.load_for_analysis(
        source, project.analysis_wav
    )

    progress("F0 추출 중 (Rust 엔진)...")
    engine_runner.run_f0(
        project.analysis_wav, project.pitch_json
    )

    progress("음표 경계 검출 중...")
    raw = engine_runner.run_boundary(
        project.analysis_wav,
        project.pitch_json,
        project.notes_raw_json,
    )

    progress("음표 정제 중...")
    project.notes = note_refiner.refine(raw)

    progress("BPM 추정 중...")
    tempo_wav = project.analysis_wav
    bgm = audio_loader.find_tempo_source(source)
    if bgm:
        progress("BPM 추정 중 (반주 스템 사용)...")
        tempo_wav = str(Path(work_dir) / "tempo.wav")
        audio_loader.load_for_analysis(bgm, tempo_wav)
    rhythm = engine_runner.run_tempo(
        tempo_wav, project.rhythm_json
    )
    project.bpm = float(rhythm.get("bpm", 120.0))
    project.beat_offset = float(rhythm.get("offset", 0.0))

    progress(
        f"분석 완료: 음표 {len(project.notes)}개, "
        f"BPM {project.bpm:.1f}"
    )
    return project
