"""MusicXML(score-partwise 3.1) 생성."""

import logging
import xml.etree.ElementTree as ET

from core.chords import chord_to_xml_parts
from models.note import Note
from musicxml import tab as tab_calc, timebase

log = logging.getLogger(__name__)

STEP_ALTER = [
    ("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0),
    ("F", 0), ("F", 1), ("G", 0), ("G", 1), ("A", 0),
    ("A", 1), ("B", 0),
]
STEP_ALTER_FLAT = [
    ("C", 0), ("D", -1), ("D", 0), ("E", -1), ("E", 0),
    ("F", 0), ("G", -1), ("G", 0), ("A", -1), ("A", 0),
    ("B", -1), ("B", 0),
]
_MAJOR_PC = (0, 2, 4, 5, 7, 9, 11)


def estimate_fifths(notes: list[Note]) -> int:
    """노트 분포에서 임시표가 가장 적은 조표(fifths: -5~+6) 추정."""
    if not notes:
        return 0
    weights = [0.0] * 12
    for n in notes:
        weights[n.midi % 12] += max(0.05, float(n.duration))
    best_f, best_score = 0, -1.0
    for fifths in range(-5, 7):
        tonic = (fifths * 7) % 12
        scale = {(tonic + x) % 12 for x in _MAJOR_PC}
        score = sum(weights[pc] for pc in scale)
        if score > best_score + 1e-6 or (
            abs(score - best_score) <= 1e-6 and abs(fifths) < abs(best_f)
        ):
            best_f, best_score = fifths, score
    return best_f
TYPE_MAP = {
    16: ("whole", False), 12: ("half", True),
    8: ("half", False), 6: ("quarter", True),
    4: ("quarter", False), 3: ("eighth", True),
    2: ("eighth", False), 1: ("16th", False),
}
DOCTYPE = (
    '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD '
    'MusicXML 3.1 Partwise//EN" '
    '"http://www.musicxml.org/dtds/partwise.dtd">'
)


def export_musicxml(
    notes: list[Note],
    path: str,
    bpm: float = 120.0,
    offset: float = 0.0,
    title: str = "AutoScoreMaker",
    landscape: bool = False,
    part_name: str = "Vocal",
    tab: bool | None = None,
    meter: str = "4/4",
    chords: list[str] | None = None,
) -> None:
    """노트 목록을 MusicXML 파일로 저장."""
    beats_num, beat_type, m_div = timebase.measure_divisions(meter)
    elements = timebase.to_elements(notes, bpm, offset)
    measures = timebase.split_measures(elements, m_div)
    safe_title = title.strip() or "AutoScoreMaker"
    if len(safe_title) > 72:
        safe_title = safe_title[:71] + "…"
    med_midi = sorted(n.midi for n in notes)[len(notes) // 2] if notes else 60
    fifths = estimate_fifths(notes)
    pitch_table = STEP_ALTER_FLAT if fifths < 0 else STEP_ALTER
    tuning = tab_calc.tuning_for(part_name)
    use_tab = (tuning is not None) if tab is None else (tab and tuning is not None)
    tab_map = tab_calc.compute_tab_positions(notes, part_name) if use_tab else {}

    root = ET.Element(
        "score-partwise", {"version": "3.1"},
    )
    work = ET.SubElement(root, "work")
    ET.SubElement(work, "work-title").text = safe_title
    if landscape:
        _add_landscape_layout(root)
    plist = ET.SubElement(root, "part-list")
    sp = ET.SubElement(
        plist, "score-part", {"id": "P1"},
    )
    ET.SubElement(sp, "part-name").text = part_name or "Vocal"

    part = ET.SubElement(root, "part", {"id": "P1"})
    in_word = False
    prev_chord = ""
    for i, elems in enumerate(measures):
        m = ET.SubElement(
            part, "measure", {"number": str(i + 1)},
        )
        if i == 0:
            _attributes(m, med_midi, fifths, tuning if use_tab else None, beats_num, beat_type)
            _tempo(m, bpm)
        if chords and i < len(chords) and chords[i] and chords[i] != prev_chord:
            _add_harmony(m, chords[i])
            prev_chord = chords[i]
        for _, dur, note, tie in elems:
            el, in_word = _note_xml(
                dur, note, tie, pitch_table,
                staff=1 if use_tab else None, in_word=in_word,
            )
            m.append(el)
        if use_tab:
            bk = ET.SubElement(m, "backup")
            ET.SubElement(bk, "duration").text = str(m_div)
            for _, dur, note, tie in elems:
                tech = tab_map.get(id(note)) if note is not None else None
                el2, _ = _note_xml(dur, note, tie, pitch_table, staff=2, voice="2", tech=tech)
                m.append(el2)

    ET.indent(root)
    body = ET.tostring(
        root, encoding="unicode", xml_declaration=False,
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write(DOCTYPE + "\n")
        f.write(body)
    log.info(
        "MusicXML 저장: %s (%d마디)", path, len(measures),
    )


def _add_harmony(m: ET.Element, chord: str) -> None:
    parsed = chord_to_xml_parts(chord)
    if parsed is None:
        return
    step, alter, kind = parsed
    h = ET.SubElement(m, "harmony")
    r = ET.SubElement(h, "root")
    ET.SubElement(r, "root-step").text = step
    if alter:
        ET.SubElement(r, "root-alter").text = str(alter)
    ET.SubElement(h, "kind").text = kind


def _add_landscape_layout(root: ET.Element) -> None:
    defs = ET.SubElement(root, "defaults")
    sc = ET.SubElement(defs, "scaling")
    ET.SubElement(sc, "millimeters").text = "7.05556"
    ET.SubElement(sc, "tenths").text = "40"
    pl = ET.SubElement(defs, "page-layout")
    ET.SubElement(pl, "page-height").text = "1190.55"
    ET.SubElement(pl, "page-width").text = "1683.78"
    pm = ET.SubElement(pl, "page-margins", {"type": "both"})
    for tag in ("left-margin", "right-margin", "top-margin", "bottom-margin"):
        ET.SubElement(pm, tag).text = "56.69"


def _attributes(
    m: ET.Element,
    med_midi: int = 60,
    fifths: int = 0,
    tuning: tuple[int, ...] | None = None,
    beats: int = 4,
    beat_type: int = 4,
) -> None:
    a = ET.SubElement(m, "attributes")
    ET.SubElement(a, "divisions").text = str(timebase.DIV)
    key = ET.SubElement(a, "key")
    ET.SubElement(key, "fifths").text = str(fifths)
    time = ET.SubElement(a, "time")
    ET.SubElement(time, "beats").text = str(beats)
    ET.SubElement(time, "beat-type").text = str(beat_type)
    if tuning is not None:
        ET.SubElement(a, "staves").text = "2"
    clef = ET.SubElement(a, "clef", {"number": "1"} if tuning is not None else {})
    if med_midi < 42:
        ET.SubElement(clef, "sign").text = "F"
        ET.SubElement(clef, "line").text = "4"
    else:
        ET.SubElement(clef, "sign").text = "G"
        ET.SubElement(clef, "line").text = "2"
        if med_midi < 58:
            ET.SubElement(clef, "clef-octave-change").text = "-1"
    if tuning is not None:
        clef2 = ET.SubElement(a, "clef", {"number": "2"})
        ET.SubElement(clef2, "sign").text = "TAB"
        ET.SubElement(clef2, "line").text = "5"
        sd = ET.SubElement(a, "staff-details", {"number": "2"})
        ET.SubElement(sd, "staff-lines").text = str(len(tuning))
        for line_idx, open_midi in enumerate(reversed(tuning), 1):
            step, alter, octv = tab_calc.midi_to_tuning_xml(open_midi)
            st = ET.SubElement(sd, "staff-tuning", {"line": str(line_idx)})
            ET.SubElement(st, "tuning-step").text = step
            if alter:
                ET.SubElement(st, "tuning-alter").text = str(alter)
            ET.SubElement(st, "tuning-octave").text = str(octv)


def _tempo(m: ET.Element, bpm: float) -> None:
    d = ET.SubElement(
        m, "direction", {"placement": "above"},
    )
    dt = ET.SubElement(d, "direction-type")
    met = ET.SubElement(dt, "metronome")
    ET.SubElement(met, "beat-unit").text = "quarter"
    ET.SubElement(met, "per-minute").text = f"{bpm:g}"
    ET.SubElement(
        d, "sound", {"tempo": f"{bpm:g}"},
    )


def _note_xml(
    dur: int,
    note: Note | None,
    tie: str,
    pitch_table=STEP_ALTER,
    staff: int | None = None,
    voice: str = "1",
    tech: tuple[int, int] | None = None,
    in_word: bool = False,
) -> tuple[ET.Element, bool]:
    el = ET.Element("note")
    if note is None:
        ET.SubElement(el, "rest")
    else:
        step, alter = pitch_table[note.midi % 12]
        p = ET.SubElement(el, "pitch")
        ET.SubElement(p, "step").text = step
        if alter:
            ET.SubElement(p, "alter").text = str(alter)
        ET.SubElement(p, "octave").text = str(
            note.midi // 12 - 1
        )
    ET.SubElement(el, "duration").text = str(dur)
    _ties(el, tie)
    ET.SubElement(el, "voice").text = voice
    t = TYPE_MAP.get(dur)
    if t:
        ET.SubElement(el, "type").text = t[0]
        if t[1]:
            ET.SubElement(el, "dot")
    if staff is not None:
        ET.SubElement(el, "staff").text = str(staff)
    _notations(el, tie, tech)
    next_in_word = in_word
    if note is not None and note.lyric and \
            tie in ("", "start") and (staff in (None, 1)):
        ly = ET.SubElement(el, "lyric")
        raw_lyr = note.lyric.strip()
        if raw_lyr == "_":
            ET.SubElement(ly, "extend")
            next_in_word = False
        elif raw_lyr.endswith("-") and len(raw_lyr) > 1:
            ET.SubElement(ly, "syllabic").text = "middle" if in_word else "begin"
            ET.SubElement(ly, "text").text = raw_lyr[:-1]
            next_in_word = True
        else:
            ET.SubElement(ly, "syllabic").text = "end" if in_word else "single"
            ET.SubElement(ly, "text").text = raw_lyr
            next_in_word = False
    return el, next_in_word


def _ties(el: ET.Element, tie: str) -> None:
    if tie in ("stop", "both"):
        ET.SubElement(el, "tie", {"type": "stop"})
    if tie in ("start", "both"):
        ET.SubElement(el, "tie", {"type": "start"})


def _notations(
    el: ET.Element, tie: str, tech: tuple[int, int] | None = None,
) -> None:
    if not tie and tech is None:
        return
    no = ET.SubElement(el, "notations")
    if tie in ("stop", "both"):
        ET.SubElement(no, "tied", {"type": "stop"})
    if tie in ("start", "both"):
        ET.SubElement(no, "tied", {"type": "start"})
    if tech is not None:
        tc = ET.SubElement(no, "technical")
        ET.SubElement(tc, "string").text = str(tech[0])
        ET.SubElement(tc, "fret").text = str(tech[1])
