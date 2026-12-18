"""분석 파이프라인: 로드 → F0 → Boundary → 정제."""

import json
import logging
import time
from pathlib import Path
from typing import Callable

from core import ai_transcriber, audio_loader, engine_runner, note_refiner
from models.project import Project
from project import project_manager

log = logging.getLogger(__name__)

ProgressCb = Callable[[str], None]


def analyze(
    source: str,
    work_dir: str,
    progress: ProgressCb = lambda msg: None,
    *,
    engine_mode: str = "lite",
    track_index: int = 0,
) -> Project:
    """음원 전체 분석. 완료된 Project 반환."""
    project = Project(source=source, work_dir=work_dir)
    Path(work_dir).mkdir(parents=True, exist_ok=True)

    cache_meta = Path(work_dir) / "project.json"
    if cache_meta.exists():
        try:
            with open(cache_meta, encoding="utf-8") as f:
                meta = json.load(f)
            cache_signature = meta.get("source_signature", "")
            if (
                meta.get("source") == source
                and cache_signature
                and cache_signature == project_manager.source_signature(source)
                and Path(project.notes_clean_json).exists()
            ):
                cached = project_manager.load(str(cache_meta))
                log.info("캐시 재사용: %s", work_dir)
                progress(f"캐시 재사용: 음표 {len(cached.notes)}개")
                return cached
        except Exception:
            log.warning("캐시 메타데이터 무시: %s", cache_meta)

    stage_start = time.perf_counter()
    progress("오디오 변환 중 (모노 16kHz)...")
    audio_loader.load_for_analysis(
        source, project.analysis_wav
    )
    log.info("단계 소요: 오디오 변환 %.3fs (%s)", time.perf_counter() - stage_start, source)

    stage_start = time.perf_counter()
    progress("Rust 엔진 배치 분석 중 (F0 + 경계 + 템포)...")
    bgm = audio_loader.find_tempo_source(source)
    tempo_wav = project.analysis_wav
    if bgm:
        progress("BPM 추정 중 (반주 스템 사용)...")
        tempo_wav = str(Path(work_dir) / "tempo.wav")
        audio_loader.load_for_analysis(bgm, tempo_wav)
    raw = engine_runner.run_batch(
        project.analysis_wav,
        project.pitch_json,
        project.notes_raw_json,
        project.rhythm_json,
        tempo_wav,
    )
    log.info("단계 소요: Rust 배치 %.3fs (%s)", time.perf_counter() - stage_start, source)

    stage_start = time.perf_counter()
    progress("음표 정제 중...")
    chosen_raw = raw
    if engine_mode == "ai":
        progress("정밀 AI 모델 라우팅 중...")
        ai_notes, ai_msg = ai_transcriber.transcribe_ai(
            project.analysis_wav, source, track_index=track_index,
        )
        log.info("AI 채보 라우팅: %s (%s)", ai_msg, source)
        if ai_notes is not None:
            chosen_raw = ai_notes
        else:
            progress(f"{ai_msg} — 저사양 엔진 사용")
    project.notes = note_refiner.refine(chosen_raw)
    log.info("단계 소요: 음표 정제 %.3fs (%s)", time.perf_counter() - stage_start, source)

    stage_start = time.perf_counter()
    progress("분석 결과 읽는 중...")
    with open(project.rhythm_json, encoding="utf-8") as f:
        rhythm = json.load(f)
    log.info("단계 소요: 결과 읽기 %.3fs (%s)", time.perf_counter() - stage_start, source)
    project.bpm = float(rhythm.get("bpm", 120.0))
    project.beat_offset = float(rhythm.get("offset", 0.0))

    progress(
        f"분석 완료: 음표 {len(project.notes)}개, "
        f"BPM {project.bpm:.1f}"
    )
    project_manager.save(project)
    return project
