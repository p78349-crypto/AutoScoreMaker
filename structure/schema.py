# encoding: utf-8
"""곡 구조 분석(structure.json) 스키마 및 직렬화."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class SectionItem:
    """곡 내 단일 구조 구간."""

    start: float
    end: float
    section_type: str
    label: str
    confidence: float = 0.0


@dataclass(frozen=True)
class TimeRange:
    """시간 구간(start, end)."""

    start: float
    end: float


@dataclass
class SongStructure:
    """곡 구조 분석 전체 결과."""

    duration_sec: float
    detected_instruments: list[str] = field(default_factory=list)
    recommended_preset: str = "general"
    sections: list[SectionItem] = field(default_factory=list)
    skip_asr_ranges: list[TimeRange] = field(default_factory=list)
    spoken_ranges: list[TimeRange] = field(default_factory=list)
    schema_version: str = "1.0"

    def save_json(self, out_path: Path) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": self.schema_version,
            "duration_sec": round(self.duration_sec, 3),
            "detected_instruments": self.detected_instruments,
            "recommended_preset": self.recommended_preset,
            "sections": [asdict(s) for s in self.sections],
            "skip_asr_ranges": [asdict(r) for r in self.skip_asr_ranges],
            "spoken_ranges": [asdict(r) for r in self.spoken_ranges],
        }
        out_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return out_path

    @classmethod
    def load_json(cls, path: Path) -> "SongStructure":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            schema_version=data.get("schema_version", "1.0"),
            duration_sec=float(data.get("duration_sec", 0.0)),
            detected_instruments=list(data.get("detected_instruments", [])),
            recommended_preset=str(data.get("recommended_preset", "general")),
            sections=[SectionItem(**s) for s in data.get("sections", [])],
            skip_asr_ranges=[
                TimeRange(**r) for r in data.get("skip_asr_ranges", [])
            ],
            spoken_ranges=[
                TimeRange(**r) for r in data.get("spoken_ranges", [])
            ],
        )
