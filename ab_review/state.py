# encoding: utf-8
"""A/B 구간 검수 상태 및 reviewed_sections 관리."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ReviewSegment:
    """검수 대상 단일 구간."""

    seg_id: str
    start: float
    end: float
    label: str
    verified: bool = False
    edited_notes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReviewSegment":
        return cls(
            seg_id=str(data.get("seg_id", "sec_001")),
            start=float(data.get("start", 0.0)),
            end=float(data.get("end", 0.0)),
            label=str(data.get("label", "구간")),
            verified=bool(data.get("verified", False)),
            edited_notes=int(data.get("edited_notes", 0)),
        )


@dataclass
class ReviewState:
    """전체 검수 구간 목록 및 현재 선택 상태."""

    segments: list[ReviewSegment] = field(default_factory=list)
    current_idx: int = 0

    def current(self) -> ReviewSegment | None:
        if 0 <= self.current_idx < len(self.segments):
            return self.segments[self.current_idx]
        return None

    def mark_verified(self) -> int | None:
        """현재 구간을 교정 완료 처리하고 다음 미검수 인덱스 반환."""
        cur = self.current()
        if cur is None:
            return None
        cur.verified = True
        for offset in range(1, len(self.segments) + 1):
            nxt = (self.current_idx + offset) % len(self.segments)
            if not self.segments[nxt].verified:
                self.current_idx = nxt
                return nxt
        return None

    def progress_text(self) -> str:
        done = sum(1 for s in self.segments if s.verified)
        return f"{done}/{len(self.segments)} 완료"


def build_review_segments(
    duration_sec: float,
    notes: list[Any],
    chunk_sec: float = 8.0,
) -> list[ReviewSegment]:
    """음원 길이와 저신뢰도 음표를 기준으로 기본 검수 구간 생성."""
    total = max(duration_sec, max((n.end for n in notes), default=chunk_sec))
    segs: list[ReviewSegment] = []
    t = 0.0
    idx = 1
    while t < total - 0.2:
        en = min(total, t + chunk_sec)
        low_cnt = sum(
            1 for n in notes
            if n.start < en and n.end > t
            and getattr(n, "confidence", 1.0) < 0.6
        )
        tag = f"구간 {idx}" + (f" (저신뢰 {low_cnt})" if low_cnt else "")
        segs.append(
            ReviewSegment(
                seg_id=f"sec_{idx:03d}",
                start=round(t, 3),
                end=round(en, 3),
                label=tag,
            )
        )
        t = en
        idx += 1
    return segs
