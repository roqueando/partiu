"""Indicator rules for the Painel, with the same counting rules as the spreadsheet."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Indicator:
    """Counts the records of ``source`` whose status is in ``statuses``.

    With ``amount`` the value is the sum of the final price instead of a count.
    """

    key: str
    label: str
    source: str  # orcamento | projeto | os
    statuses: tuple[str, ...]
    amount: bool = False


INDICATORS: tuple[Indicator, ...] = (
    Indicator("orcamentos_enviados", "Orçamentos enviados", "orcamento", ("Enviado",)),
    Indicator("valor_enviado", "Valor em propostas enviadas", "orcamento", ("Enviado",), amount=True),
    Indicator(
        "projetos_andamento",
        "Projetos em andamento",
        "projeto",
        ("Em desenvolvimento", "Em validação"),
    ),
    Indicator(
        "os_aberto",
        "OS em aberto",
        "os",
        (
            "Recebido",
            "Em diagnóstico",
            "Aguardando aprovação",
            "Aguardando peças",
            "Em reparo",
            "Em teste",
        ),
    ),
    Indicator("orcamentos_aprovados", "Orçamentos aprovados", "orcamento", ("Aprovado",)),
    Indicator("valor_aprovado", "Valor aprovado", "orcamento", ("Aprovado",), amount=True),
    Indicator("projetos_concluidos", "Projetos concluídos", "projeto", ("Concluído",)),
    Indicator("os_entregues", "OS entregues", "os", ("Entregue",)),
)
