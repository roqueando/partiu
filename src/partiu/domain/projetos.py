"""Projetos (PROJETOS) and their bill of materials (BOM_PROJ), with the cost formulas."""

from __future__ import annotations

from typing import Any

from .cadastros import FRENTES, Field

TOPOLOGIAS = (
    "Buck",
    "Boost",
    "Buck-Boost inversor",
    "SEPIC",
    "Flyback",
    "Forward",
    "Meia ponte",
    "Ponte completa",
    "Inversor monofásico",
    "Inversor trifásico",
    "Fonte linear",
    "Gate driver",
    "Placa eletrônica",
    "Quadro elétrico",
    "Instalação elétrica",
    "Outro",
)

PROJECT_STATUSES = (
    "Planejado",
    "Em desenvolvimento",
    "Em validação",
    "Aguardando cliente",
    "Pausado",
    "Concluído",
    "Cancelado",
)

PROJECT_STAGES = (
    "Levantamento",
    "Especificação",
    "Projeto elétrico",
    "Protótipo",
    "Validação",
    "Documentação",
    "Concluído",
)

PROJECT_FIELDS: tuple[Field, ...] = (
    Field("projeto_id", "ID Projeto", "id"),
    Field("data_abertura", "Data abertura", "date"),
    Field("cliente_id", "ID Cliente", "ref", target="clients"),
    Field("frente", "Frente", "choice", options=FRENTES),
    Field(
        "categoria",
        "Categoria",
        "choice",
        options=("Projeto", "Desenvolvimento", "Retrofit", "Instalação", "Adequação", "Outro"),
    ),
    Field("topologia", "Topologia / sistema", "choice", options=TOPOLOGIAS),
    Field("aplicacao", "Aplicação / equipamento"),
    Field("escopo", "Escopo e requisitos"),
    Field("vin_min", "Vin mín (V)", "number", minimum=0),
    Field("vin_max", "Vin máx (V)", "number", minimum=0),
    Field("vout", "Vout (V)", "number", minimum=0),
    Field("iout", "Iout (A)", "number", minimum=0),
    Field("pout", "Pout calculada (W)", "calc"),
    Field("eficiencia", "Eficiência alvo (%)", "number", minimum=0),
    Field("fsw", "Fsw (kHz)", "number", minimum=0),
    Field("isolacao", "Isolação galvânica?", "choice", options=("Sim", "Não", "A definir")),
    Field("normas", "Normas / requisitos / restrições"),
    Field("etapa", "Etapa", "choice", options=PROJECT_STAGES),
    Field("responsavel", "Responsável"),
    Field("horas", "Horas engenharia", "number", minimum=0),
    Field("custo_eng", "Custo engenharia (R$)", "calc"),
    Field("custo_bom", "Custo BOM (R$)", "calc"),
    Field("custo_base", "Custo base (R$)", "calc"),
    Field("id_orcamento", "ID Orçamento", "ref", target="budgets"),
    Field("status", "Status", "choice", options=PROJECT_STATUSES),
    Field("observacoes", "Observações"),
)

BOM_FIELDS: tuple[Field, ...] = (
    Field("bom_id", "ID BOM", "id"),
    Field("projeto_id", "ID Projeto", "ref", required=True, target="projects"),
    Field("id_insumo", "ID Insumo", "ref", target="materials"),
    Field("designador", "Designador"),
    Field("descricao", "Descrição"),
    Field("mpn", "Especificação / MPN"),
    Field("quantidade", "Quantidade", "number", required=True, minimum=0),
    Field("unidade", "Unidade"),
    Field("custo_catalogo", "Custo catálogo (R$)", "calc"),
    Field("custo_aplicado", "Custo unit. aplicado (R$)", "number", minimum=0),
    Field("custo_total", "Custo total (R$)", "calc"),
    Field("fornecedor", "Fornecedor / link"),
    Field("observacoes", "Observações"),
)


def unit_cost(catalog: float | None, applied: float | None) -> float | None:
    """The applied unit cost wins over the catalogue cost when it is filled in."""
    return applied if applied is not None else catalog


def line_total(quantity: float | None, unit: float | None) -> float | None:
    if quantity is None or unit is None:
        return None
    return quantity * unit


def project_outputs(
    row: dict[str, Any], labor_rate: float | None, bom_total: float
) -> dict[str, float | None]:
    vout, iout, hours = row.get("vout"), row.get("iout"), row.get("horas")
    pout = vout * iout if vout is not None and iout is not None else None
    engineering = hours * labor_rate if hours is not None and labor_rate is not None else None
    base = engineering + bom_total if engineering is not None else None
    return {
        "pout": pout,
        "custo_eng": engineering,
        "custo_bom": bom_total,
        "custo_base": base,
    }
