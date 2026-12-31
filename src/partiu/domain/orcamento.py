"""Orçamentos (ORCAMENTOS) and their items (ITENS_ORC), with the price formation formulas."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .cadastros import ENGINEERING_FRENTE, FRENTES, Field
from .parametros import (
    PARAM_CONTINGENCIA,
    PARAM_DESCONTO,
    PARAM_HORA_ELETRICO,
    PARAM_HORA_ENG,
    PARAM_HORA_REPARO,
    PARAM_MARGEM,
    PARAM_OVERHEAD,
    PARAM_TRIBUTOS,
    PARAM_VALIDADE,
)

BUDGET_STATUSES = (
    "Rascunho",
    "Em composição",
    "Enviado",
    "Aprovado",
    "Reprovado",
    "Expirado",
    "Cancelado",
    "Concluído",
)

MODALITIES = (
    "Projeto sob medida",
    "Reparo",
    "Manutenção",
    "Instalação",
    "Inspeção/diagnóstico",
    "Retrofit",
    "Outro",
)

BUDGET_ITEM_CATEGORIES = (
    "Material",
    "Componente",
    "Mão de obra",
    "Terceiros",
    "Deslocamento",
    "Locação",
    "Outros",
)

LABOR_CATEGORY = "Mão de obra"
REPAIR_MODALITY = "Reparo"

#: CONFIG parameters read by the budget formulas.
BUDGET_PARAMS: tuple[str, ...] = (
    PARAM_OVERHEAD,
    PARAM_CONTINGENCIA,
    PARAM_TRIBUTOS,
    PARAM_MARGEM,
    PARAM_DESCONTO,
    PARAM_VALIDADE,
    PARAM_HORA_ENG,
    PARAM_HORA_ELETRICO,
    PARAM_HORA_REPARO,
)

BUDGET_FIELDS: tuple[Field, ...] = (
    Field("orcamento_id", "ID Orçamento", "id"),
    Field("data_emissao", "Data emissão", "date"),
    Field("validade_dias", "Validade (dias)", "number", minimum=0),
    Field("cliente_id", "ID Cliente", "ref", required=True, target="clients"),
    Field("frente", "Frente", "choice", options=FRENTES),
    Field("modalidade", "Modalidade", "choice", options=MODALITIES),
    Field("escopo", "Escopo / descrição"),
    Field("status", "Status", "choice", options=BUDGET_STATUSES),
    Field("materiais", "Materiais (R$)", "calc"),
    Field("mao_obra", "Mão de obra (R$)", "calc"),
    Field("terceiros", "Terceiros (R$)", "calc"),
    Field("outros", "Deslocamento / outros (R$)", "calc"),
    Field("custo_direto", "Custo direto (R$)", "calc"),
    Field("overhead", "Overhead %", "calc"),
    Field("contingencia", "Contingência %", "calc"),
    Field("tributos", "Tributos %", "calc"),
    Field("margem_alvo", "Margem alvo %", "calc"),
    Field("desconto", "Desconto %", "number", minimum=0, maximum=1),
    Field("preco_tabela", "Preço tabela (R$)", "calc"),
    Field("preco_final", "Preço final (R$)", "calc"),
    Field("validade_ate", "Validade até", "calc"),
    Field("condicoes", "Condições / exclusões / observações"),
    Field("margem_final", "Margem após desconto %", "calc"),
)

BUDGET_ITEM_FIELDS: tuple[Field, ...] = (
    Field("item_id", "ID Item", "id"),
    Field("orcamento_id", "ID Orçamento", "ref", required=True, target="budgets"),
    Field("categoria", "Categoria", "choice", options=BUDGET_ITEM_CATEGORIES),
    Field("id_insumo", "ID Insumo", "ref", target="materials"),
    Field("descricao", "Descrição / atividade"),
    Field("quantidade", "Quantidade", "number", required=True, minimum=0),
    Field("unidade", "Unidade"),
    Field("custo_sugerido", "Custo sugerido / catálogo (R$)", "calc"),
    Field("custo_aplicado", "Custo unit. aplicado (R$)", "number", minimum=0),
    Field("custo_total", "Custo total (R$)", "calc"),
    Field("observacoes", "Observações"),
)


def budget_labor_parameter(frente: str | None, modalidade: str | None) -> str:
    """Hourly rate for a labour item, by frente and modalidade (as in ITENS_ORC)."""
    if frente == ENGINEERING_FRENTE:
        if modalidade == REPAIR_MODALITY:
            return PARAM_HORA_REPARO
        return PARAM_HORA_ENG
    return PARAM_HORA_ELETRICO


def budget_outputs(
    row: dict[str, Any],
    category_totals: dict[str, float],
    params: dict[str, float | None],
) -> dict[str, Any]:
    """Price formation: direct cost, overhead, contingency, taxes and margin.

    ``desconto`` and ``validade_dias`` fall back to the CONFIG defaults when blank.
    """

    def total(*categories: str) -> float:
        return sum(category_totals.get(c, 0.0) for c in categories)

    materials = total("Material", "Componente")
    labor = total(LABOR_CATEGORY)
    third = total("Terceiros")
    other = total("Deslocamento", "Locação", "Outros")
    direct = materials + labor + third + other

    overhead = params.get(PARAM_OVERHEAD) or 0.0
    contingency = params.get(PARAM_CONTINGENCIA) or 0.0
    tax = params.get(PARAM_TRIBUTOS) or 0.0
    margin = params.get(PARAM_MARGEM) or 0.0

    discount = row.get("desconto")
    if discount is None:
        discount = params.get(PARAM_DESCONTO) or 0.0
    validity = row.get("validade_dias")
    if validity is None:
        validity = params.get(PARAM_VALIDADE)

    cost_loaded = direct * (1 + overhead) * (1 + contingency)
    denominator = 1 - tax - margin
    table_price = 0.0 if denominator <= 0 else cost_loaded / denominator
    final_price = table_price * (1 - discount)
    margin_after = None if final_price <= 0 else (final_price * (1 - tax) - cost_loaded) / final_price

    issued = row.get("data_emissao")
    valid_until = None
    if issued and validity is not None:
        valid_until = (date.fromisoformat(issued) + timedelta(days=int(validity))).isoformat()

    return {
        "materiais": materials,
        "mao_obra": labor,
        "terceiros": third,
        "outros": other,
        "custo_direto": direct,
        "overhead": overhead,
        "contingencia": contingency,
        "tributos": tax,
        "margem_alvo": margin,
        "preco_tabela": table_price,
        "preco_final": final_price,
        "validade_ate": valid_until,
        "margem_final": margin_after,
    }
