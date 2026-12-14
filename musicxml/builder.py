"""MusicXML(score-partwise 3.1) 생성."""

import logging
import xml.etree.ElementTree as ET

from models.note import Note
from musicxml import timebase

log = logging.getLogger(__name__)

STEP_ALTER = [
    ("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0),
    ("F", 0), ("F", 1), ("G", 0), ("G", 1), ("A", 0),
    ("A", 1), ("B", 0),
]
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
) -> None:
    """노트 목록을 MusicXML 파일로 저장."""
    elements = timebase.to_elements(notes, bpm, offset)
    measures = timebase.split_measures(elements)

    root = ET.Element(
        "score-partwise", {"version": "3.1"},
    )
    work = ET.SubElement(root, "work")
    ET.SubElement(work, "work-title").text = title
    plist = ET.SubElement(root, "part-list")
    sp = ET.SubElement(
        plist, "score-part", {"id": "P1"},
    )
    ET.SubElement(sp, "part-name").text = "Vocal"

    part = ET.SubElement(root, "part", {"id": "P1"})
    for i, elems in enumerate(measures):
        m = ET.SubElement(
            part, "measure", {"number": str(i + 1)},
        )
        if i == 0:
            _attributes(m)
            _tempo(m, bpm)
        for _, dur, note, tie in elems:
            m.append(_note_xml(dur, note, tie))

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


def _attributes(m: ET.Element) -> None:
    a = ET.SubElement(m, "attributes")
    ET.SubElement(a, "divisions").text = str(timebase.DIV)
    key = ET.SubElement(a, "key")
    ET.SubElement(key, "fifths").text = "0"
    time = ET.SubElement(a, "time")
    ET.SubElement(time, "beats").text = "4"
    ET.SubElement(time, "beat-type").text = "4"
    clef = ET.SubElement(a, "clef")
    ET.SubElement(clef, "sign").text = "G"
    ET.SubElement(clef, "line").text = "2"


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
    dur: int, note: Note | None, tie: str
) -> ET.Element:
    el = ET.Element("note")
    if note is None:
        ET.SubElement(el, "rest")
    else:
        step, alter = STEP_ALTER[note.midi % 12]
        p = ET.SubElement(el, "pitch")
        ET.SubElement(p, "step").text = step
        if alter:
            ET.SubElement(p, "alter").text = str(alter)
        ET.SubElement(p, "octave").text = str(
            note.midi // 12 - 1
        )
    ET.SubElement(el, "duration").text = str(dur)
    _ties(el, tie)
    ET.SubElement(el, "voice").text = "1"
    t = TYPE_MAP.get(dur)
    if t:
        ET.SubElement(el, "type").text = t[0]
        if t[1]:
            ET.SubElement(el, "dot")
    _notations(el, tie)
    if note is not None and note.lyric and \
            tie in ("", "start"):
        ly = ET.SubElement(el, "lyric")
        ET.SubElement(ly, "syllabic").text = "single"
        ET.SubElement(ly, "text").text = note.lyric
    return el


def _ties(el: ET.Element, tie: str) -> None:
    if tie in ("stop", "both"):
        ET.SubElement(el, "tie", {"type": "stop"})
    if tie in ("start", "both"):
        ET.SubElement(el, "tie", {"type": "start"})


def _notations(el: ET.Element, tie: str) -> None:
    if not tie:
        return
    no = ET.SubElement(el, "notations")
    if tie in ("stop", "both"):
        ET.SubElement(no, "tied", {"type": "stop"})
    if tie in ("start", "both"):
        ET.SubElement(no, "tied", {"type": "start"})
