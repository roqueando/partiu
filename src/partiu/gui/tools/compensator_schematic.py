"""Schematic of the error-amplifier compensator, with the calculated value on each part.

Layout: the inverting input comes from ``Rin``. The feedback network sits
between the inverting node and the output. Tipo III adds the ``Rg``/``Cg``
branch in parallel with ``Rin``.
"""

from __future__ import annotations

import tkinter as tk

WIDTH = 540
HEIGHT = 330

_X_IN = 40        # input terminal
_X_BYPASS = 130   # left bus of the Rin branch
_X_N = 300        # inverting node bus
_X_FB = 450       # output bus of the feedback network
_Y_IN = 190       # inverting node row
_Y_OUT = 220      # output row
_Y_BYPASS = 260   # Rg/Cg branch row
_Y_F1 = 60        # top feedback branch row
_Y_F2 = 120       # lower feedback branch row
_LINE = "#333"


def _resistor(canvas: tk.Canvas, cx: float, y: float) -> None:
    canvas.create_rectangle(cx - 18, y - 6, cx + 18, y + 6, outline=_LINE, fill="white")


def _capacitor(canvas: tk.Canvas, cx: float, y: float) -> None:
    canvas.create_line(cx - 4, y - 9, cx - 4, y + 9, fill=_LINE, width=2)
    canvas.create_line(cx + 4, y - 9, cx + 4, y + 9, fill=_LINE, width=2)


def _dot(canvas: tk.Canvas, x: float, y: float) -> None:
    canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=_LINE, outline=_LINE)


def _series(
    canvas: tk.Canvas,
    x0: float,
    x1: float,
    y: float,
    parts: list[tuple[str, str]],
    sides: list[str],
    values: dict[str, str],
) -> None:
    """Chain of parts (``("R"|"C", key)``) from x0 to x1 on row y.

    ``sides`` tells whether each value label goes above or below its part.
    """
    centers = [x0 + (x1 - x0) * (i + 1) / (len(parts) + 1) for i in range(len(parts))]
    x = x0
    for (kind, key), cx, side in zip(parts, centers, sides):
        if kind == "R":
            canvas.create_line(x, y, cx - 18, y, fill=_LINE)
            _resistor(canvas, cx, y)
            x = cx + 18
        else:
            canvas.create_line(x, y, cx - 4, y, fill=_LINE)
            _capacitor(canvas, cx, y)
            x = cx + 4
        label = f"{key} = {values.get(key, '—')}"
        if side == "above":
            canvas.create_text(cx, y - 14, text=label, anchor="s", font=("", 9, "bold"))
        else:
            canvas.create_text(cx, y + 14, text=label, anchor="n", font=("", 9, "bold"))
    canvas.create_line(x, y, x1, y, fill=_LINE)


def draw(canvas: tk.Canvas, stages: int, values: dict[str, str]) -> None:
    """Redraw the compensator of ``stages`` lead stages (0 = Tipo I, 1 = II, 2 = III).

    ``values`` maps ``Rin``, ``Cf``, ``Rf``, ``Cp``, ``Rg``, ``Cg`` to the
    formatted value shown next to each part.
    """
    canvas.delete("all")

    # Op-amp (inverting input on the upper left, non-inverting on the lower left).
    canvas.create_polygon(350, 160, 350, 280, 420, 220, outline=_LINE, fill="", width=2)
    canvas.create_text(338, 186, text="-", font=("", 11, "bold"))
    canvas.create_text(338, 254, text="+", font=("", 11, "bold"))
    canvas.create_line(350, 250, 330, 250, fill=_LINE)
    canvas.create_line(330, 250, 330, 298, fill=_LINE)
    canvas.create_text(330, 302, text="Vref", anchor="n")

    # Input: Vout through the divider, then Rin into the inverting node.
    canvas.create_text(_X_IN, 172, text="Vout x H", anchor="w")
    canvas.create_line(_X_IN, _Y_IN, _X_BYPASS, _Y_IN, fill=_LINE)
    _series(canvas, _X_BYPASS, _X_N, _Y_IN, [("R", "Rin")], ["above"], values)
    canvas.create_line(_X_N, _Y_IN, 350, _Y_IN, fill=_LINE)

    # Feedback network between the inverting node and the output.
    if stages == 0:
        branches = [(_Y_F2, [("C", "Cf")], ["above"])]
    else:
        branches = [
            (_Y_F1, [("C", "Cp")], ["above"]),
            (_Y_F2, [("R", "Rf"), ("C", "Cf")], ["above", "below"]),
        ]
    top = min(y for y, _parts, _sides in branches)
    canvas.create_line(_X_N, top, _X_N, _Y_IN, fill=_LINE)
    canvas.create_line(_X_FB, top, _X_FB, _Y_OUT, fill=_LINE)
    for y, parts, sides in branches:
        _series(canvas, _X_N, _X_FB, y, parts, sides, values)

    # Output.
    canvas.create_line(420, _Y_OUT, _X_FB, _Y_OUT, fill=_LINE)
    canvas.create_text(_X_FB + 12, _Y_OUT, text="Vc", anchor="w", font=("", 10, "bold"))
    _dot(canvas, _X_N, _Y_IN)
    _dot(canvas, _X_FB, _Y_OUT)

    # Tipo III: Rg and Cg in parallel with Rin.
    if stages == 2:
        canvas.create_line(_X_BYPASS, _Y_IN, _X_BYPASS, _Y_BYPASS, fill=_LINE)
        canvas.create_line(_X_N, _Y_IN, _X_N, _Y_BYPASS, fill=_LINE)
        _series(
            canvas, _X_BYPASS, _X_N, _Y_BYPASS,
            [("R", "Rg"), ("C", "Cg")], ["below", "above"], values,
        )
        _dot(canvas, _X_BYPASS, _Y_IN)
        _dot(canvas, _X_N, _Y_BYPASS)
