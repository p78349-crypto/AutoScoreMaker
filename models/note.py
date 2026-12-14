"""음표 데이터 모델."""

from dataclasses import dataclass
import re

NAMES = [
    "C", "C#", "D", "D#", "E", "F",
    "F#", "G", "G#", "A", "A#", "B",
]


def midi_to_name(midi: int) -> str:
    """MIDI 번호를 음이름("A4" 등)으로 변환."""
    octave = midi // 12 - 1
    return f"{NAMES[midi % 12]}{octave}"


def name_to_midi(text: str) -> int:
    """음이름 표기를 MIDI 번호로 변환.

    지원: C4, C#4, Db4, Bb3
    """
    s = text.strip().upper().replace(" ", "")
    match = re.fullmatch(r"([A-G])(#{1}|B)?(-?\d+)", s)
    if not match:
        raise ValueError(
            "예: C4, F#5, Bb3 형식으로 입력하세요"
        )
    step = match.group(1)
    accidental = match.group(2) or ""
    octave = int(match.group(3))
    base = {"C": 0, "D": 2, "E": 4, "F": 5,
            "G": 7, "A": 9, "B": 11}[step]
    if accidental == "#":
        base += 1
    elif accidental.upper() == "B":
        base -= 1
    midi = (octave + 1) * 12 + base
    if not 0 <= midi <= 127:
        raise ValueError("옥타브 범위는 C-1~G9 입니다")
    return midi


@dataclass(eq=False)
class Note:
    """검출된 단일 음표. eq=False: 편집기 선택이 객체 동일성 기준."""

    start: float        # 초
    end: float          # 초
    midi: int           # 0~127
    name: str           # "A4"
    confidence: float   # 0~1
    lyric: str = ""     # 정렬된 가사 음절

    @property
    def duration(self) -> float:
        return self.end - self.start

    @classmethod
    def from_dict(cls, d: dict) -> "Note":
        return cls(
            start=float(d["start"]),
            end=float(d["end"]),
            midi=int(d["midi"]),
            name=str(d.get("note") or midi_to_name(int(d["midi"]))),
            confidence=float(d.get("confidence", 0.0)),
            lyric=str(d.get("lyric", "")),
        )

    def to_dict(self) -> dict:
        out = {
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "midi": self.midi,
            "note": self.name,
            "confidence": round(self.confidence, 3),
        }
        if self.lyric:
            out["lyric"] = self.lyric
        return out
