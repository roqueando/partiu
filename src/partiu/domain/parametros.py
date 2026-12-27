"""CONFIG parameters: the spreadsheet's starting values and the rates used by the formulas."""

from __future__ import annotations

from .cadastros import ENGINEERING_FRENTE

PARAM_NOME = "Nome comercial"
PARAM_MOEDA = "Moeda"
PARAM_OVERHEAD = "Overhead operacional (%)"
PARAM_CONTINGENCIA = "Reserva técnica / contingência (%)"
PARAM_TRIBUTOS = "Tributos estimados (%)"
PARAM_MARGEM = "Margem líquida alvo (%)"
PARAM_DESCONTO = "Desconto padrão (%)"
PARAM_HORA_ENG = "Hora engenharia industrial (R$/h)"
PARAM_HORA_ELETRICO = "Hora serviço elétrico (R$/h)"
PARAM_HORA_REPARO = "Hora reparo bancada (R$/h)"
PARAM_TAXA_VISITA = "Taxa mínima de visita (R$)"
PARAM_KM = "Deslocamento por km (R$/km)"
PARAM_GARANTIA = "Garantia padrão (meses)"
PARAM_VALIDADE = "Validade padrão proposta (dias)"

#: (parametro, valor, descricao), as in the spreadsheet's CONFIG sheet.
DEFAULT_PARAMETERS: tuple[tuple[str, str, str], ...] = (
    (PARAM_NOME, "DELLNI Soluções", "Nome exibido na proposta."),
    (PARAM_MOEDA, "BRL (R$)", "Moeda-base."),
    (PARAM_OVERHEAD, "0.12", "Custos indiretos administrativos/estrutura sobre custo direto."),
    (PARAM_CONTINGENCIA, "0.05", "Reserva para risco, retrabalho e variações de escopo."),
    (PARAM_TRIBUTOS, "0.06", "Estimativa sobre preço de venda; confirme com a contabilidade."),
    (PARAM_MARGEM, "0.25", "Margem desejada após tributos estimados."),
    (PARAM_DESCONTO, "0", "Desconto inicial; pode ser alterado no orçamento."),
    (PARAM_HORA_ENG, "120", "Referência de projeto/desenvolvimento de eletrônica industrial."),
    (PARAM_HORA_ELETRICO, "95", "Referência de mão de obra residencial/comercial."),
    (PARAM_HORA_REPARO, "100", "Referência de diagnóstico/reparo de eletrônica industrial."),
    (PARAM_TAXA_VISITA, "120", "Valor mínimo de deslocamento/visita, se aplicável."),
    (PARAM_KM, "1.8", "Referência de custo/cobrança por km."),
    (PARAM_GARANTIA, "3", "Prazo inicial; ajustar conforme contrato e legislação."),
    (PARAM_VALIDADE, "15", "Prazo comercial inicial."),
)


def project_labor_parameter(frente: str | None) -> str:
    """Hourly rate used for engineering hours of a project."""
    return PARAM_HORA_ENG if frente == ENGINEERING_FRENTE else PARAM_HORA_ELETRICO


def os_labor_parameter(frente: str | None) -> str:
    """Hourly rate used for labour hours of a service order."""
    return PARAM_HORA_REPARO if frente == ENGINEERING_FRENTE else PARAM_HORA_ELETRICO
