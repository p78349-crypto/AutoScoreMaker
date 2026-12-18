# encoding: utf-8
"""yamnet-onnx 기반 노이즈 마스킹·악기 음색 매핑·가중치 분기."""
from __future__ import annotations

from pathlib import Path

from structure import SongStructure, analyze_wav_structure


def analyze_review_context(
    wav_16k: Path,
    model_dir: Path | None = None,
) -> dict[str, object]:
    """음원에서 신스 프리셋, 가중치(타악기 vs 지속음), 마스킹 구간 추출."""
    try:
        st: SongStructure = analyze_wav_structure(
            wav_16k, model_dir=model_dir, min_section_sec=1.5
        )
    except FileNotFoundError:
        return {
            "preset": "general",
            "onset_weight": 0.65,
            "mask_ranges": [],
        }

    preset = st.recommended_preset or "general"
    onset_weight = 0.75 if preset in ("piano", "guitar", "drums") else 0.45
    mask_ranges = [(r.start, r.end) for r in st.spoken_ranges]
    return {
        "preset": preset,
        "onset_weight": onset_weight,
        "mask_ranges": mask_ranges,
    }
