"""Cadastros workspace: one tab per registry (Parâmetros, Clientes, Serviços, Materiais)."""

from __future__ import annotations

from tkinter import ttk
from typing import Any, Callable

from ...domain.cadastros import (
    CLIENT_FIELDS,
    CONFIG_FIELDS,
    MATERIAL_FIELDS,
    SERVICE_FIELDS,
    Field,
)
from ..widgets import FieldSpec
from .base import CrudView


def field_spec(field: Field) -> FieldSpec:
    if field.kind == "choice":
        return FieldSpec(
            label=field.label,
            key=field.name,
            kind="combobox",
            required=field.required,
            options=[(option, option) for option in field.options],
        )
    return FieldSpec(
        label=field.label,
        key=field.name,
        kind="number" if field.kind == "number" else "entry",
        required=field.required,
        readonly=field.kind == "id",
    )


class RegistryView(CrudView):
    registry: str = ""
    singular: str = ""
    field_defs: tuple[Field, ...] = ()

    @property
    def title_singular(self) -> str:
        return self.singular

    def form_fields(self) -> list[FieldSpec]:
        return [field_spec(f) for f in self.field_defs if f.kind != "calc"]

    def fetch(self, search: str | None) -> list[dict[str, Any]]:
        return self.db.list_records(self.registry, search)

    def create(self, data: dict[str, Any]) -> None:
        self.db.create_record(self.registry, data)

    def update(self, pk: int, data: dict[str, Any]) -> None:
        self.db.update_record(self.registry, pk, data)

    def delete_record(self, pk: int) -> None:
        self.db.delete_record(self.registry, pk)


class ConfigView(RegistryView):
    title = "Parâmetros"
    singular = "Parâmetro"
    registry = "config"
    field_defs = CONFIG_FIELDS
    columns = [
        ("parametro", "Parâmetro", 260),
        ("valor", "Valor", 160),
        ("descricao", "Descrição", 360),
    ]


class ClientsView(RegistryView):
    title = "Clientes"
    singular = "Cliente"
    registry = "clients"
    field_defs = CLIENT_FIELDS
    columns = [
        ("cliente_id", "ID", 100),
        ("nome", "Nome", 220),
        ("tipo", "Tipo", 120),
        ("cpf_cnpj", "CPF/CNPJ", 140),
        ("cidade_uf", "Cidade/UF", 160),
        ("telefone", "Telefone", 120),
        ("condicao_pagamento", "Condição", 160),
    ]


class ServicesView(RegistryView):
    title = "Serviços"
    singular = "Serviço"
    registry = "services"
    field_defs = SERVICE_FIELDS
    columns = [
        ("codigo", "Código", 100),
        ("frente", "Frente", 160),
        ("categoria", "Categoria", 120),
        ("servico_padrao", "Serviço padrão", 260),
        ("unidade", "Unidade", 80),
        ("horas_referencia", "Horas", 70),
    ]


class MaterialsView(RegistryView):
    title = "Materiais"
    singular = "Material"
    registry = "materials"
    field_defs = MATERIAL_FIELDS
    columns = [
        ("id_insumo", "ID", 100),
        ("categoria", "Categoria", 120),
        ("descricao", "Descrição", 260),
        ("mpn", "MPN", 140),
        ("custo_unitario", "Custo", 90),
        ("estoque_atual", "Estoque", 80),
        ("estoque_minimo", "Mínimo", 80),
        ("localizacao", "Local", 120),
    ]


class CadastrosView(ttk.Frame):
    def __init__(self, parent, db, on_status: Callable[[str], None] | None = None):
        super().__init__(parent)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=4, pady=4)
        for view_cls in (ConfigView, ClientsView, ServicesView, MaterialsView):
            notebook.add(view_cls(notebook, db, on_status=on_status), text=view_cls.title)
