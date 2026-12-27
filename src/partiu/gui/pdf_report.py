"""PDF reports with reportlab: the budget report and the Painel report."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..domain.painel import INDICATORS
from .formatting import format_brl, format_number

_STYLES = getSampleStyleSheet()
_TITLE = ParagraphStyle("PartiuTitle", parent=_STYLES["Title"], fontSize=16, alignment=0, spaceAfter=6)
_HEADING = ParagraphStyle("PartiuHeading", parent=_STYLES["Heading3"], fontSize=11, spaceBefore=12, spaceAfter=4)
_BODY = _STYLES["BodyText"]
_CELL = ParagraphStyle("PartiuCell", parent=_BODY, fontSize=9, leading=11)
_PRICE = ParagraphStyle("PartiuPrice", parent=_BODY, fontSize=18, leading=22, spaceAfter=4)
_FOOTER = ParagraphStyle("PartiuFooter", parent=_BODY, fontSize=8, textColor=colors.grey)


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _cell(value: Any) -> Paragraph:
    """Wrapped text cell (long descriptions)."""
    return Paragraph(escape(_text(value)).replace("\n", "<br/>"), _CELL)


def _money(value: float | None) -> str:
    return "—" if value is None else format_brl(value)


def _percent(value: float | None) -> str:
    return "—" if value is None else f"{format_number(value * 100, 2)} %"


def _number(value: float | None) -> str:
    return "" if value is None else format_number(value)


def _table(
    rows: list[list[Any]],
    widths: list[float],
    right_columns: tuple[int, ...] = (),
    header: bool = False,
) -> Table:
    table = Table(rows, colWidths=widths)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#BBBBBB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")))
    for column in right_columns:
        style.append(("ALIGN", (column, 0), (column, -1), "RIGHT"))
    table.setStyle(TableStyle(style))
    return table


def _document(path: Path | str, title: str, author: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=title,
        author=author,
    )


def render_budget_pdf(
    path: Path | str,
    budget: dict[str, Any],
    items: list[dict[str, Any]],
    company: str,
    include_costs: bool,
    today: date,
) -> None:
    """Budget report. ``include_costs`` adds item costs and the price formation (internal use)."""
    code = budget["orcamento_id"]
    width = A4[0] - 4 * cm
    story: list[Any] = [
        Paragraph(escape(f"{company} | Orçamento {code}"), _TITLE),
        Spacer(1, 4),
    ]

    info = [
        ["Cliente", budget.get("cliente_nome") or budget.get("cliente_id")],
        ["Frente", budget.get("frente")],
        ["Modalidade", budget.get("modalidade")],
        ["Status", budget.get("status")],
        ["Data de emissão", budget.get("data_emissao")],
        ["Validade até", budget.get("validade_ate")],
    ]
    story.append(_table([[_cell(k), _cell(v)] for k, v in info], [4 * cm, width - 4 * cm]))

    if budget.get("escopo"):
        story += [Paragraph("Escopo e descrição da solução", _HEADING), _cell(budget["escopo"])]

    story.append(Paragraph("Itens", _HEADING))
    if include_costs:
        rows: list[list[Any]] = [
            [_cell("Categoria"), _cell("Descrição"), _cell("Qtd"), _cell("Unid."),
             _cell("Custo unit."), _cell("Custo total")],
        ]
        for item in items:
            quantity = item.get("quantidade")
            total = item.get("custo_total")
            unit = total / quantity if total is not None and quantity else None
            rows.append([
                _cell(item.get("categoria")),
                _cell(item.get("descricao")),
                _number(quantity),
                _cell(item.get("unidade")),
                _money(unit),
                _money(total),
            ])
        widths = [3 * cm, width - 15.5 * cm, 1.5 * cm, 2 * cm, 4 * cm, 4 * cm]
        story.append(_table(rows, widths, right_columns=(2, 4, 5), header=True))
    else:
        rows = [[_cell("Descrição"), _cell("Qtd"), _cell("Unid.")]]
        for item in items:
            rows.append([
                _cell(item.get("descricao") or item.get("categoria")),
                _number(item.get("quantidade")),
                _cell(item.get("unidade")),
            ])
        story.append(_table(rows, [width - 5.5 * cm, 2.5 * cm, 3 * cm], right_columns=(1,), header=True))

    if include_costs:
        story.append(Paragraph("Formação do preço (uso interno)", _HEADING))
        composition = [
            ("Materiais", _money(budget.get("materiais"))),
            ("Mão de obra", _money(budget.get("mao_obra"))),
            ("Terceiros", _money(budget.get("terceiros"))),
            ("Deslocamento / outros", _money(budget.get("outros"))),
            ("Custo direto", _money(budget.get("custo_direto"))),
            ("Overhead", _percent(budget.get("overhead"))),
            ("Contingência", _percent(budget.get("contingencia"))),
            ("Tributos", _percent(budget.get("tributos"))),
            ("Margem alvo", _percent(budget.get("margem_alvo"))),
            ("Preço tabela", _money(budget.get("preco_tabela"))),
        ]
        if budget.get("desconto"):
            composition.append(("Desconto", _percent(budget.get("desconto"))))
        composition += [
            ("Preço final", _money(budget.get("preco_final"))),
            ("Margem após desconto", _percent(budget.get("margem_final"))),
        ]
        rows = [[_cell(label), _cell(value)] for label, value in composition]
        story.append(_table(rows, [width - 5 * cm, 5 * cm], right_columns=(1,)))

    story.append(Paragraph("Investimento", _HEADING))
    story.append(Paragraph(escape(_money(budget.get("preco_final"))), _PRICE))
    if budget.get("validade_ate"):
        story.append(_cell(f"Proposta válida até {budget['validade_ate']}."))

    if budget.get("condicoes"):
        story += [Paragraph("Condições, exclusões e observações", _HEADING), _cell(budget["condicoes"])]

    story += [Spacer(1, 16), Paragraph(escape(f"Gerado em {today.strftime('%d/%m/%Y')}"), _FOOTER)]
    _document(path, f"Orçamento {code}", company).build(story)


def render_dashboard_pdf(
    path: Path | str,
    values: dict[str, float],
    company: str,
    today: date,
) -> None:
    """Painel report: the eight indicators as a table."""
    width = A4[0] - 4 * cm
    rows: list[list[Any]] = [[_cell("Indicador"), _cell("Valor")]]
    for indicator in INDICATORS:
        value = values.get(indicator.key, 0)
        shown = _money(value) if indicator.amount else str(int(value))
        rows.append([_cell(indicator.label), shown])

    story = [
        Paragraph(escape(f"{company} | Painel de gestão"), _TITLE),
        Paragraph(escape(f"Gerado em {today.strftime('%d/%m/%Y')}"), _FOOTER),
        Spacer(1, 12),
        _table(rows, [width - 5 * cm, 5 * cm], right_columns=(1,), header=True),
    ]
    _document(path, "Painel de gestão", company).build(story)
