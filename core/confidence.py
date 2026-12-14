"""신뢰도 등급 (초록/노랑/빨강)."""

GREEN = 0.80
YELLOW = 0.50


def grade(confidence: float) -> str:
    """신뢰도 → 등급 문자열."""
    if confidence >= GREEN:
        return "green"
    if confidence >= YELLOW:
        return "yellow"
    return "red"


def grade_color(confidence: float) -> str:
    """Tkinter 표시용 색상 코드."""
    return {
        "green": "#2e8b57",
        "yellow": "#b8860b",
        "red": "#b22222",
    }[grade(confidence)]
