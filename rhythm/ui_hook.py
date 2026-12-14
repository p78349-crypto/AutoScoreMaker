"""양자화 UI 훅."""

from rhythm.quantizer import quantize


def quantize_notes(win) -> None:
    """BPM 격자(1/16)로 노트 스냅 (undo 가능)."""
    if not win.project:
        return
    win.roll.apply_notes(quantize(
        win.roll.get_notes(),
        win.project.bpm,
        win.project.beat_offset,
    ))
    win._on_edited()
