"""Brazilian number and currency formatting for the Professional screens."""

from __future__ import annotations


def format_number(value: float, decimals: int = 2) -> str:
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def format_brl(value: float) -> str:
    return "R$ " + format_number(value)
