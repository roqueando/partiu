"""Ordens de serviço (OS_REPAROS), their items (ITENS_OS) and the electrical checklist."""

from __future__ import annotations

from typing import Any

from .cadastros import FRENTES, Field

SERVICE_TYPES = (
    "Diagnóstico",
    "Reparo eletrônico",
    "Manutenção preventiva",
    "Manutenção corretiva",
    "Instalação",
    "Inspeção/medição",
    "Adequação",
    "Outro",
)

OS_STATUSES = (
    "Recebido",
    "Em diagnóstico",
    "Aguardando aprovação",
    "Aguardando peças",
    "Em reparo",
    "Em teste",
    "Aguardando retirada",
    "Entregue",
    "Cancelado",
)

ITEM_CATEGORIES = ("Material", "Componente", "Terceiros", "Deslocamento", "Locação", "Outros")

CHECK_LOCATIONS = ("Residencial", "Comercial", "Industrial", "Condomínio", "Outro")
CHECK_RESULTS = ("Conforme", "Não conforme", "Não avaliado", "N/A")
CHECK_STATUSES = ("Pendente", "Conforme", "Não conforme", "Requer intervenção", "Concluído")

OS_FIELDS: tuple[Field, ...] = (
    Field("os_id", "ID OS", "id"),
    Field("data_entrada", "Data de entrada", "date"),
    Field("cliente_id", "ID Cliente", "ref", target="clients"),
    Field("frente", "Frente", "choice", options=FRENTES),
    Field("tipo_atendimento", "Tipo de atendimento", "choice", options=SERVICE_TYPES),
    Field("equipamento", "Equipamento / instalação"),
    Field("marca_modelo", "Marca / modelo"),
    Field("serie", "Nº série / circuito / local"),
    Field("sintoma", "Sintoma / solicitação"),
    Field("condicao_recebimento", "Condição de recebimento"),
    Field("diagnostico", "Diagnóstico técnico"),
    Field("servico", "Serviço executado"),
    Field("testes", "Testes e medições finais"),
    Field("tecnico", "Técnico responsável"),
    Field("horas", "Horas aplicadas", "number", minimum=0),
    Field("custo_mao_obra", "Custo mão de obra (R$)", "calc"),
    Field("custo_pecas", "Materiais / peças (R$)", "calc"),
    Field("outros_custos", "Terceiros / deslocamento (R$)", "number", minimum=0),
    Field("custo_total", "Custo total (R$)", "calc"),
    Field("id_orcamento", "ID Orçamento", "ref", target="budgets"),
    Field("status", "Status", "choice", options=OS_STATUSES),
    Field("data_saida", "Data de saída", "date"),
    Field("garantia", "Garantia (meses)", "calc"),
    Field("observacoes", "Observações"),
)

OS_ITEM_FIELDS: tuple[Field, ...] = (
    Field("item_id", "ID Item OS", "id"),
    Field("os_id", "ID OS", "ref", required=True, target="os"),
    Field("categoria", "Categoria", "choice", options=ITEM_CATEGORIES),
    Field("id_insumo", "ID Insumo", "ref", target="materials"),
    Field("descricao", "Descrição"),
    Field("quantidade", "Quantidade", "number", required=True, minimum=0),
    Field("unidade", "Unidade"),
    Field("custo_catalogo", "Custo catálogo (R$)", "calc"),
    Field("custo_aplicado", "Custo unit. aplicado (R$)", "number", minimum=0),
    Field("custo_total", "Custo total (R$)", "calc"),
    Field("observacoes", "Observações"),
)

CHECK_FIELDS: tuple[Field, ...] = (
    Field("registro_id", "ID Registro", "id"),
    Field("data", "Data", "date"),
    Field("cliente_id", "ID Cliente", "ref", target="clients"),
    Field("tipo_local", "Tipo de local", "choice", options=CHECK_LOCATIONS),
    Field("endereco", "Endereço / setor"),
    Field("circuito", "Circuito / ponto"),
    Field("carga", "Descrição da carga"),
    Field("tensao", "Tensão medida (V)", "number", minimum=0),
    Field("corrente", "Corrente medida (A)", "number", minimum=0),
    Field("condutor", "Condutor (mm²)", "number", minimum=0),
    Field("protecao", "Proteção (A)", "number", minimum=0),
    Field("dr", "DR/IDR", "choice", options=CHECK_RESULTS),
    Field("dps", "DPS", "choice", options=CHECK_RESULTS),
    Field("aterramento", "Aterramento / PE", "choice", options=CHECK_RESULTS),
    Field("continuidade", "Continuidade PE", "choice", options=CHECK_RESULTS),
    Field("isolacao", "Isolação (MΩ)", "number", minimum=0),
    Field("polaridade", "Polaridade", "choice", options=CHECK_RESULTS),
    Field("teste_funcional", "Teste funcional", "choice", options=CHECK_RESULTS),
    Field("achado", "Não conformidade / achado"),
    Field("acao", "Ação recomendada"),
    Field("responsavel", "Responsável"),
    Field("status", "Status", "choice", options=CHECK_STATUSES),
)


def os_outputs(
    row: dict[str, Any],
    labor_rate: float | None,
    parts_total: float,
    warranty: float | None,
) -> dict[str, float | None]:
    hours, outros = row.get("horas"), row.get("outros_custos")
    labor = hours * labor_rate if hours is not None and labor_rate is not None else None
    total = (labor or 0.0) + parts_total + (outros or 0.0)
    return {
        "custo_mao_obra": labor,
        "custo_pecas": parts_total,
        "custo_total": total,
        "garantia": warranty,
    }
