# encoding: utf-8
"""AutoScoreMaker A/B 구간 검수·파형 동기화 모듈."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from ab_review.panel import ABReviewWindow


def open_ab_review_window(
    parent: Any,
    wav_path: Path,
    notes: list[Any],
    *,
    on_notes_changed: Callable[[], None] | None = None,
    reviewed_sections: list[dict[str, Any]] | None = None,
    on_sections_changed: Callable[[list[dict[str, Any]]], None] | None = None,
    engine_mode: str = "lite",
    source_name: str = "",
) -> ABReviewWindow:
    """파형 동기화 A/B 검수 독립 창 열기."""
    return ABReviewWindow(
        parent,
        wav_path,
        notes,
        on_notes_changed=on_notes_changed,
        reviewed_sections=reviewed_sections,
        on_sections_changed=on_sections_changed,
        engine_mode=engine_mode,
        source_name=source_name,
    )


__all__ = ["ABReviewWindow", "open_ab_review_window"]
