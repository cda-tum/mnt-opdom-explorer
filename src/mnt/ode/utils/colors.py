"""Convert configured plot and SVG colors to Qt colors."""

from __future__ import annotations

from PyQt6.QtGui import QColor

# Legacy plot settings use single-letter colors and the Tableau ten-color cycle.
_TABLEAU = dict(
    zip(
        ["blue", "orange", "green", "red", "purple", "brown", "pink", "gray", "olive", "cyan"],
        ["1f77b4", "ff7f0e", "2ca02c", "d62728", "9467bd", "8c564b", "e377c2", "7f7f7f", "bcbd22", "17becf"],
        strict=True,
    )
)
_ALIASES = {
    "r": "red",
    "g": "#008000",
    "b": "blue",
    "k": "black",
    "w": "white",
    "m": "#bf00bf",
    "c": "#00bfbf",
    "y": "#bfbf00",
    "rebeccapurple": "#663399",
    "none": "transparent",
}


def parse_color(value: str) -> QColor:
    """Parse a Qt name, plot alias, grayscale fraction or CSS hex color with optional trailing alpha.

    Returns:
        The color with its configured opacity.

    Raises:
        ValueError: If the value is not a supported color.
    """
    name = value.lower()
    if name.startswith("tab:") and name[4:] in _TABLEAU:
        name = "#" + _TABLEAU[name[4:]]
    elif value.startswith("C") and value[1:].isdigit():
        name = "#" + tuple(_TABLEAU.values())[int(value[1:]) % 10]
    elif name.startswith("#") and len(name) in (5, 9):
        digits = name[1:]
        if len(digits) == 4:
            digits = "".join(ch * 2 for ch in digits)
        # QColor parses eight hex digits as ARGB, while the settings use RGBA.
        name = "#" + digits[6:] + digits[:6]
    color = QColor(_ALIASES.get(name, name))
    if color.isValid():
        return color
    gray = float(value)
    if 0 <= gray <= 1:
        return QColor.fromRgbF(gray, gray, gray)
    msg = f"Invalid color: {value}"
    raise ValueError(msg)
