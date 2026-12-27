import pytest

from partiu.adapters.professional_repository import ProfessionalRepository
from partiu.domain.painel import INDICATORS

#: Price factor with the spreadsheet defaults: (1 + overhead) * (1 + contingency) / (1 - tax - margin)
FACTOR = (1 + 0.12) * (1 + 0.05) / (1 - 0.06 - 0.25)


@pytest.fixture
def repo(tmp_path):
    db = ProfessionalRepository(tmp_path / "partiu-professional.db")
    db.create_record("clients", {"cliente_id": "cli-1", "nome": "Ana"})
    yield db
    db.close()


def _budget(repo, code, status, direct_cost):
    repo.create_record(
        "budgets",
        {"orcamento_id": code, "cliente_id": "cli-1", "status": status, "data_emissao": "2026-01-10"},
    )
    repo.create_record(
        "budget_items",
        {"item_id": f"{code}-1", "orcamento_id": code, "categoria": "Material",
         "quantidade": 1, "custo_aplicado": direct_cost},
    )


def test_empty_database_gives_zero_for_every_indicator(repo):
    values = repo.dashboard()
    assert set(values) == {i.key for i in INDICATORS}
    assert all(v == 0 for v in values.values())


def test_counts_and_sums_follow_the_spreadsheet_rules(repo):
    _budget(repo, "O-1", "Enviado", 100)
    _budget(repo, "O-2", "Enviado", 50)
    _budget(repo, "O-3", "Aprovado", 200)
    _budget(repo, "O-4", "Rascunho", 999)
    for code, status in [("P1", "Em desenvolvimento"), ("P2", "Em validação"), ("P3", "Concluído")]:
        repo.create_record("projects", {"projeto_id": code, "status": status})
    for code, status in [("S1", "Recebido"), ("S2", "Em teste"), ("S3", "Entregue")]:
        repo.create_record("os", {"os_id": code, "status": status})

    values = repo.dashboard()
    assert values["orcamentos_enviados"] == 2
    assert values["valor_enviado"] == pytest.approx(FACTOR * 150, abs=0.01)
    assert values["orcamentos_aprovados"] == 1
    assert values["valor_aprovado"] == pytest.approx(FACTOR * 200, abs=0.01)
    assert values["projetos_andamento"] == 2
    assert values["projetos_concluidos"] == 1
    assert values["os_aberto"] == 2
    assert values["os_entregues"] == 1
