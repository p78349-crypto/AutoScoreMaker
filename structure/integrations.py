# encoding: utf-8
"""structure.json 기반 가사·노트·악보 연계 유틸리티."""
from __future__ import annotations

from typing import Any

from structure.schema import SongStructure, TimeRange


def _covered_ratio(
    start: float, end: float, ranges: list[TimeRange]
) -> float:
    dur = max(end - start, 0.001)
    cov = 0.0
    for rng in ranges:
        ov = min(end, rng.end) - max(start, rng.start)
        if ov > 0:
            cov += ov
    return cov / dur


def filter_lyrics_segments(
    segments: list[dict[str, Any]],
    structure: SongStructure,
    overlap_ratio: float = 0.8,
) -> list[dict[str, Any]]:
    """전주/간주/후주(skip_asr_ranges) 내 Whisper 가사 환각 제거."""
    return [
        seg for seg in segments
        if _covered_ratio(
            float(seg["start"]),
            float(seg["end"]),
            structure.skip_asr_ranges,
        ) < overlap_ratio
    ]


def filter_spoken_notes(
    notes: list[dict[str, Any]],
    structure: SongStructure,
    overlap_ratio: float = 0.7,
) -> list[dict[str, Any]]:
    """대사(spoken_ranges) 구간의 비음악성 채보 노이즈 노트 제거."""
    return [
        n for n in notes
        if _covered_ratio(
            float(n["start"]),
            float(n["end"]),
            structure.spoken_ranges,
        ) < overlap_ratio
    ]


def to_staff_markers(structure: SongStructure) -> list[dict[str, Any]]:
    """악보/피아노롤 표시용 섹션 마커 목록 변환."""
    return [
        {"time": s.start, "type": s.section_type, "label": s.label}
        for s in structure.sections
    ]
