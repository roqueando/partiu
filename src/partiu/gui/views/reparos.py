"""Reparos workspace: service orders, their items and the electrical checklist."""

from __future__ import annotations

from tkinter import ttk
from typing import Callable

from ...domain.reparos import CHECK_FIELDS, OS_FIELDS, OS_ITEM_FIELDS
from .cadastros import RegistryView


class OsView(RegistryView):
    title = "Ordens de serviço"
    singular = "Ordem de serviço"
    registry = "os"
    field_defs = OS_FIELDS
    columns = [
        ("os_id", "OS", 90),
        ("cliente_id", "Cliente", 90),
        ("frente", "Frente", 160),
        ("tipo_atendimento", "Atendimento", 160),
        ("status", "Status", 150),
        ("custo_total", "Custo total", 100),
    ]


class OsItemsView(RegistryView):
    title = "Itens de OS"
    singular = "Item de OS"
    registry = "os_items"
    field_defs = OS_ITEM_FIELDS
    columns = [
        ("item_id", "ID", 90),
        ("os_id", "OS", 90),
        ("categoria", "Categoria", 110),
        ("id_insumo", "Insumo", 100),
        ("quantidade", "Qtd", 60),
        ("custo_total", "Custo total", 100),
    ]


class ChecksView(RegistryView):
    title = "Checklist elétrico"
    singular = "Registro"
    registry = "checks"
    field_defs = CHECK_FIELDS
    columns = [
        ("registro_id", "ID", 90),
        ("data", "Data", 100),
        ("cliente_id", "Cliente", 90),
        ("tipo_local", "Local", 110),
        ("status", "Status", 150),
        ("achado", "Não conformidade", 260),
    ]


class ReparosView(ttk.Frame):
    def __init__(self, parent, db, on_status: Callable[[str], None] | None = None):
        super().__init__(parent)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=4, pady=4)
        for view_cls in (OsView, OsItemsView, ChecksView):
            notebook.add(view_cls(notebook, db, on_status=on_status), text=view_cls.title)
