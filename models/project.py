"""프로젝트 상태 모델."""

from dataclasses import dataclass, field
from pathlib import Path

from models.note import Note


@dataclass
class Project:
    """하나의 채보 작업 상태."""

    source: str = ""            # 원본 음원 경로
    work_dir: str = ""          # 산출물 폴더
    sample_rate: int = 16000
    bpm: float = 120.0
    beat_offset: float = 0.0
    notes: list[Note] = field(default_factory=list)
    reviewed_sections: list[dict] = field(default_factory=list)

    @property
    def analysis_wav(self) -> str:
        return str(Path(self.work_dir) / "analysis.wav")

    @property
    def pitch_json(self) -> str:
        return str(Path(self.work_dir) / "pitch.json")

    @property
    def notes_raw_json(self) -> str:
        return str(Path(self.work_dir) / "notes_raw.json")

    @property
    def notes_clean_json(self) -> str:
        return str(Path(self.work_dir) / "notes_clean.json")

    @property
    def rhythm_json(self) -> str:
        return str(Path(self.work_dir) / "rhythm.json")

    @property
    def midi_path(self) -> str:
        return str(Path(self.work_dir) / "song.mid")
