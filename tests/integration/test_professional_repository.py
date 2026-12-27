import pytest

from partiu.adapters.professional_repository import ProfessionalRepository


@pytest.fixture
def repo(tmp_path):
    db = ProfessionalRepository(tmp_path / "partiu-professional.db")
    yield db
    db.close()


def test_client_crud_roundtrip(repo):
    repo.create_record("clients", {"cliente_id": "cli-1", "nome": "Ana", "tipo": "Pessoa física"})
    [row] = repo.list_records("clients")
    assert row["cliente_id"] == "CLI-1"
    assert row["nome"] == "Ana"

    repo.update_record("clients", row["pk"], {"cliente_id": "OUTRO", "nome": "Ana Lima"})
    [row] = repo.list_records("clients")
    assert row["cliente_id"] == "CLI-1"  # ID de negócio é imutável
    assert row["nome"] == "Ana Lima"

    repo.delete_record("clients", row["pk"])
    assert repo.list_records("clients") == []


def test_duplicate_id_is_reported_in_portuguese(repo):
    repo.create_record("services", {"codigo": "SRV-1", "servico_padrao": "Revisão"})
    with pytest.raises(ValueError, match="Já existe.*SRV-1"):
        repo.create_record("services", {"codigo": "srv-1", "servico_padrao": "Outro"})


def test_invalid_record_is_not_saved(repo):
    with pytest.raises(ValueError):
        repo.create_record("materials", {"id_insumo": "MAT-1", "descricao": ""})
    assert repo.list_records("materials") == []


def test_search_matches_any_column(repo):
    repo.create_record("materials", {"id_insumo": "RES-1", "descricao": "Resistor 10k"})
    repo.create_record("materials", {"id_insumo": "CAP-1", "descricao": "Capacitor"})
    rows = repo.list_records("materials", search="10k")
    assert [r["id_insumo"] for r in rows] == ["RES-1"]


def test_numbers_and_dates_are_stored_typed(repo):
    repo.create_record(
        "materials",
        {
            "id_insumo": "MAT-9",
            "descricao": "Fio",
            "custo_unitario": "1,5",
            "data_cotacao": "2026-02-10",
            "estoque_atual": "3",
        },
    )
    [row] = repo.list_records("materials")
    assert row["custo_unitario"] == 1.5
    assert row["estoque_atual"] == 3.0
    assert row["data_cotacao"] == "2026-02-10"


def test_delete_is_blocked_when_record_is_referenced(repo, monkeypatch):
    from partiu.adapters import professional_repository as module

    repo.conn.execute("CREATE TABLE IF NOT EXISTS uso (codigo TEXT)")
    repo.conn.execute("INSERT INTO uso (codigo) VALUES ('SRV-1')")
    repo.conn.commit()
    monkeypatch.setitem(module.REFERENCES, "services", (("uso", "codigo"),))

    repo.create_record("services", {"codigo": "SRV-1", "servico_padrao": "Revisão"})
    [row] = repo.list_records("services")
    with pytest.raises(ValueError, match="em uso"):
        repo.delete_record("services", row["pk"])
    assert len(repo.list_records("services")) == 1
