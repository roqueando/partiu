"""Projetos workspace: projects, their BOM and the two pre-sizing calculators."""

from __future__ import annotations

from tkinter import ttk
from typing import Callable

from ...domain.projetos import BOM_FIELDS, PROJECT_FIELDS
from .cadastros import RegistryView
from .calculadoras import DcDcCalculatorView, InverterCalculatorView


class ProjectsView(RegistryView):
    title = "Projetos"
    singular = "Projeto"
    registry = "projects"
    field_defs = PROJECT_FIELDS
    columns = [
        ("projeto_id", "ID", 100),
        ("cliente_id", "Cliente", 90),
        ("frente", "Frente", 160),
        ("topologia", "Topologia", 130),
        ("etapa", "Etapa", 120),
        ("status", "Status", 130),
        ("custo_base", "Custo base", 100),
    ]


class BomView(RegistryView):
    title = "BOM"
    singular = "Item do BOM"
    registry = "bom"
    field_defs = BOM_FIELDS
    columns = [
        ("bom_id", "ID", 90),
        ("projeto_id", "Projeto", 90),
        ("id_insumo", "Insumo", 100),
        ("descricao", "Descrição", 200),
        ("quantidade", "Qtd", 60),
        ("custo_total", "Custo total", 100),
    ]


class ProjetosView(ttk.Frame):
    def __init__(self, parent, db, on_status: Callable[[str], None] | None = None):
        super().__init__(parent)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=4, pady=4)
        notebook.add(ProjectsView(notebook, db, on_status=on_status), text="Projetos")
        notebook.add(BomView(notebook, db, on_status=on_status), text="BOM")
        notebook.add(DcDcCalculatorView(notebook), text="Calc. DC-DC")
        notebook.add(InverterCalculatorView(notebook), text="Calc. inversor")
