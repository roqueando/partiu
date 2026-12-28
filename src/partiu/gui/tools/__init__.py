"""Partiu engineering tools registry (GUI).

Each tool is a :class:`Tool` entry with an ``launch`` callback receiving
``(master, db, search_inventory)``.  Adding a new tool is just registering it
here; the main window's ``Tools`` menu is built from :data:`TOOLS`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .eseries import launch as eseries_launch
from .flyback import launch as flyback_launch
from .pic_programmer import launch as pic_programmer_launch
from .mouser import launch as mouser_launch
from .repairs import launch as repairs_launch
from .transformer_id import launch as transformer_id_launch


@dataclass
class Tool:
    """A single entry in the Tools menu."""

    id: str
    label: str
    launch: Callable


TOOLS: list[Tool] = [
    Tool(id="flyback_dcm", label="Calculador de Conversor Flyback DCM", launch=flyback_launch),
    Tool(
        id="transformer_id",
        label="Identificador de Transformador (flyback / AC)…",
        launch=transformer_id_launch,
    ),
    Tool(
        id="commercial_values",
        label="Valores comerciais (Componentes Passivos)",
        launch=eseries_launch,
    ),
    Tool(id="mouser_lookup", label="Buscador Mouser", launch=mouser_launch),
    Tool(id="repairs", label="Reparos", launch=repairs_launch),
    Tool(
        id="pic_programmer",
        label="Programador PIC10/12/16 (K150)…",
        launch=pic_programmer_launch,
    ),
]
