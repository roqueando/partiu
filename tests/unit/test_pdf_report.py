from datetime import date

import pdfplumber
import pytest

from partiu.gui.pdf_report import render_budget_pdf, render_dashboard_pdf


@pytest.fixture
def budget():
    return {
        "orcamento_id": "O-1",
        "cliente_nome": "Ana <b>Lima</b> & Filhos",
        "cliente_id": "CLI-1",
        "frente": "Eletrônica industrial",
        "modalidade": "Reparo",
        "status": "Enviado",
        "data_emissao": "2026-01-10",
        "validade_ate": "2026-01-25",
        "escopo": "Conserto da fonte chaveada",
        "condicoes": "Garantia de 3 meses",
        "materiais": 100.0,
        "mao_obra": 200.0,
        "terceiros": 0.0,
        "outros": 0.0,
        "custo_direto": 300.0,
        "overhead": 0.12,
        "contingencia": 0.05,
        "tributos": 0.06,
        "margem_alvo": 0.25,
        "desconto": 0.1,
        "preco_tabela": 511.30,
        "preco_final": 460.17,
        "margem_final": 0.2,
    }


ITEMS = [
    {"categoria": "Material", "descricao": "Resistor 10k", "quantidade": 4,
     "unidade": "un", "custo_total": 2.0},
    {"categoria": "Mão de obra", "descricao": "Diagnóstico", "quantidade": 2,
     "unidade": "h", "custo_total": 200.0},
]


def _text(path) -> str:
    with pdfplumber.open(path) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def test_client_budget_pdf_has_price_and_no_costs(budget, tmp_path):
    path = tmp_path / "orcamento.pdf"
    render_budget_pdf(path, budget, ITEMS, "DELLNI Soluções", include_costs=False,
                      today=date(2026, 1, 10))
    assert path.read_bytes().startswith(b"%PDF")
    text = _text(path)
    assert "DELLNI Soluções | Orçamento O-1" in text
    assert "Ana <b>Lima</b> & Filhos" in text
    assert "R$ 460,17" in text
    assert "Resistor 10k" in text
    assert "Formação do preço" not in text


def test_internal_budget_pdf_includes_price_formation(budget, tmp_path):
    path = tmp_path / "orcamento-interno.pdf"
    render_budget_pdf(path, budget, ITEMS, "DELLNI Soluções", include_costs=True,
                      today=date(2026, 1, 10))
    text = _text(path)
    assert "Formação do preço (uso interno)" in text
    assert "Custo direto" in text
    assert "R$ 300,00" in text
    assert "Desconto" in text


def test_dashboard_pdf_lists_indicators(tmp_path):
    path = tmp_path / "painel.pdf"
    render_dashboard_pdf(path, {"orcamentos_enviados": 3, "valor_enviado": 1234.5},
                         "DELLNI Soluções", date(2026, 12, 27))
    text = _text(path)
    assert "DELLNI Soluções | Painel de gestão" in text
    assert "Gerado em 27/12/2026" in text
    assert "Orçamentos enviados" in text
    assert "R$ 1.234,50" in text
