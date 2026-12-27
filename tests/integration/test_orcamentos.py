import pytest

from partiu.adapters.professional_repository import ProfessionalRepository

#: (1 + overhead) * (1 + contingency) / (1 - tax - margin), the spreadsheet's CONFIG defaults
FACTOR = (1 + 0.12) * (1 + 0.05) / (1 - 0.06 - 0.25)


@pytest.fixture
def repo(tmp_path):
    db = ProfessionalRepository(tmp_path / "partiu-professional.db")
    db.create_record("clients", {"cliente_id": "cli-1", "nome": "Ana Lima"})
    db.create_record(
        "materials", {"id_insumo": "res-1", "descricao": "Resistor", "custo_unitario": 0.5}
    )
    yield db
    db.close()


def _budget(repo, code="o-1", **extra):
    data = {
        "orcamento_id": code,
        "cliente_id": "cli-1",
        "data_emissao": "2026-01-10",
        "frente": "Eletrônica industrial",
        "modalidade": "Reparo",
        "status": "Rascunho",
        **extra,
    }
    repo.create_record("budgets", data)


def _row(rows, **match):
    [row] = [r for r in rows if all(r[k] == v for k, v in match.items())]
    return row


def test_price_is_direct_cost_loaded_by_config_formulas(repo):
    _budget(repo)
    repo.create_record(
        "budget_items",
        {"item_id": "i-1", "orcamento_id": "O-1", "categoria": "Material",
         "quantidade": 1, "custo_aplicado": 100},
    )
    row = _row(repo.list_records("budgets"), orcamento_id="O-1")
    assert row["materiais"] == 100
    assert row["custo_direto"] == 100
    assert row["preco_tabela"] == pytest.approx(100 * FACTOR, abs=0.01)
    assert row["preco_final"] == pytest.approx(row["preco_tabela"], abs=0.01)
    assert row["margem_final"] == pytest.approx(0.25, rel=1e-3)


def test_labour_uses_repair_rate_for_electronics_repair(repo):
    _budget(repo)
    repo.create_record(
        "budget_items",
        {"item_id": "i-1", "orcamento_id": "O-1", "categoria": "Mão de obra", "quantidade": 2},
    )
    item = _row(repo.list_records("budget_items"), item_id="I-1")
    assert item["custo_sugerido"] == 100  # Hora reparo bancada
    assert item["custo_total"] == 200
    assert _row(repo.list_records("budgets"), orcamento_id="O-1")["mao_obra"] == 200


def test_discount_and_validity_fall_back_to_config(repo):
    _budget(repo, "o-2")
    repo.create_record(
        "budget_items",
        {"item_id": "i-2", "orcamento_id": "O-2", "categoria": "Terceiros",
         "quantidade": 1, "custo_aplicado": 100},
    )
    row = _row(repo.list_records("budgets"), orcamento_id="O-2")
    assert row["validade_ate"] == "2026-01-25"  # 15 dias do CONFIG
    assert row["preco_final"] == pytest.approx(100 * FACTOR, abs=0.01)

    repo.update_record(
        "budgets", row["pk"],
        {"orcamento_id": "O-2", "cliente_id": "cli-1", "data_emissao": "2026-01-10",
         "validade_dias": "30", "desconto": "0,1"},
    )
    row = _row(repo.list_records("budgets"), orcamento_id="O-2")
    assert row["validade_ate"] == "2026-02-09"
    assert row["preco_final"] == pytest.approx(100 * FACTOR * 0.9, abs=0.01)


def test_discount_must_be_a_fraction(repo):
    with pytest.raises(ValueError, match="Desconto % não pode ser maior que 1"):
        _budget(repo, "o-3", desconto=5)


def test_budget_needs_existing_client(repo):
    with pytest.raises(ValueError, match="ID Cliente CLI-404 não está cadastrado"):
        _budget(repo, "o-4", cliente_id="cli-404")


def test_budget_with_items_cannot_be_deleted(repo):
    _budget(repo)
    repo.create_record(
        "budget_items",
        {"item_id": "i-1", "orcamento_id": "O-1", "categoria": "Outros",
         "quantidade": 1, "custo_aplicado": 10},
    )
    budget = _row(repo.list_records("budgets"), orcamento_id="O-1")
    with pytest.raises(ValueError, match="em uso"):
        repo.delete_record("budgets", budget["pk"])


def test_budget_used_by_project_cannot_be_deleted(repo):
    _budget(repo)
    repo.create_record("projects", {"projeto_id": "p-1", "id_orcamento": "o-1"})
    budget = _row(repo.list_records("budgets"), orcamento_id="O-1")
    with pytest.raises(ValueError, match="em uso"):
        repo.delete_record("budgets", budget["pk"])


def test_project_must_reference_existing_budget(repo):
    with pytest.raises(ValueError, match="ID Orçamento O-9 não está cadastrado"):
        repo.create_record("projects", {"projeto_id": "p-2", "id_orcamento": "o-9"})


def test_proposal_sheet_data(repo):
    _budget(repo, escopo="Conserto de fonte", condicoes="Garantia de 3 meses")
    repo.create_record(
        "budget_items",
        {"item_id": "i-1", "orcamento_id": "O-1", "categoria": "Outros",
         "quantidade": 1, "custo_aplicado": 100},
    )
    proposal = repo.proposal("o-1")
    assert proposal["cliente_nome"] == "Ana Lima"
    assert proposal["empresa"] == "DELLNI Soluções"
    assert proposal["escopo"] == "Conserto de fonte"
    assert proposal["preco_final"] == pytest.approx(100 * FACTOR, abs=0.01)
    assert repo.proposal("nao-existe") is None
