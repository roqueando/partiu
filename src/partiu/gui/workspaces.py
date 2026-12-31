"""Workspaces of the Professional edition, one sidebar entry each."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Workspace:
    key: str
    label: str
    description: str


WORKSPACES: tuple[Workspace, ...] = (
    Workspace("painel", "Painel", "Indicadores de orçamentos, projetos e OS."),
    Workspace("cadastros", "Cadastros", "Configurações, clientes, serviços e materiais."),
    Workspace("projetos", "Projetos", "Projetos, lista de materiais e cálculos."),
    Workspace("reparos", "Reparos", "Ordens de serviço, itens e checklists elétricos."),
    Workspace("orcamentos", "Orçamentos", "Orçamentos, itens e propostas."),
    Workspace("empresa", "Empresa", "Dados da empresa que saem nos PDFs."),
)
