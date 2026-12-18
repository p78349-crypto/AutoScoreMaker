# encoding: utf-8
"""프레임 확률을 전주/보컬/간주/후주/대사 섹션으로 매핑한다."""
from __future__ import annotations

from structure.schema import SectionItem, TimeRange

_SECTION_KO = {
    "intro": "전주",
    "vocal": "보컬",
    "instrumental": "간주",
    "outro": "후주",
    "spoken": "대사",
}


def classify_frame(scores: dict[str, float]) -> tuple[str, float]:
    """단일 프레임의 우세 역할(vocal/instrumental/spoken/silence) 판정."""
    singing = max(
        scores.get("Singing", 0.0),
        scores.get("Choir", 0.0),
        scores.get("Rapping", 0.0),
    )
    speech = max(
        scores.get("Speech", 0.0),
        scores.get("Narration, monologue", 0.0),
    )
    music = max(
        scores.get("Music", 0.0),
        scores.get("Musical instrument", 0.0),
        scores.get("Piano", 0.0),
        scores.get("Guitar", 0.0),
    )
    if singing >= 0.25:
        return "vocal", singing
    if speech >= 0.35 and music < 0.30:
        return "spoken", speech
    if music >= 0.25:
        return "instrumental", music
    return "silence", 0.0


def build_sections(
    frames: list[tuple[float, float, dict[str, float]]],
    min_section_sec: float = 2.0,
) -> tuple[list[SectionItem], list[TimeRange], list[TimeRange]]:
    """프레임 시퀀스를 병합해 섹션, ASR 스킵 구간, 대사 구간 산출."""
    if not frames:
        return [], [], []

    raw: list[tuple[float, float, str, list[float]]] = []
    for st, en, scores in frames:
        kind, conf = classify_frame(scores)
        if kind == "silence":
            continue
        if raw and raw[-1][2] == kind and st - raw[-1][1] <= 1.0:
            prev_st, _, _, confs = raw[-1]
            confs.append(conf)
            raw[-1] = (prev_st, en, kind, confs)
        else:
            raw.append((st, en, kind, [conf]))

    filtered = [r for r in raw if (r[1] - r[0]) >= min_section_sec]
    total = len(filtered)
    sections: list[SectionItem] = []
    skip_asr: list[TimeRange] = []
    spoken: list[TimeRange] = []

    for idx, (st, en, kind, confs) in enumerate(filtered):
        sec_type = kind
        if kind == "instrumental":
            if idx == 0:
                sec_type = "intro"
            elif idx == total - 1:
                sec_type = "outro"
        avg_conf = round(sum(confs) / max(len(confs), 1), 4)
        sections.append(
            SectionItem(
                start=round(st, 3),
                end=round(en, 3),
                section_type=sec_type,
                label=_SECTION_KO.get(sec_type, sec_type),
                confidence=avg_conf,
            )
        )
        if sec_type in ("intro", "instrumental", "outro"):
            skip_asr.append(TimeRange(start=round(st, 3), end=round(en, 3)))
        elif sec_type == "spoken":
            spoken.append(TimeRange(start=round(st, 3), end=round(en, 3)))

    return sections, skip_asr, spoken
