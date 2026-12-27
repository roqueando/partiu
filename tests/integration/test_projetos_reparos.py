import pytest

from partiu.adapters.professional_repository import ProfessionalRepository
from partiu.domain.parametros import (
    PARAM_HORA_ELETRICO,
    PARAM_HORA_ENG,
    PARAM_HORA_REPARO,
)


@pytest.fixture
def repo(tmp_path):
    db = ProfessionalRepository(tmp_path / "partiu-professional.db")
    yield db
    db.close()


@pytest.fixture
def base(repo):
    repo.create_record("clients", {"cliente_id": "cli-1", "nome": "Ana", "tipo": "Pessoa física"})
    repo.create_record(
        "materials", {"id_insumo": "res-10k", "descricao": "Resistor", "custo_unitario": 0.5}
    )
    repo.create_record(
        "materials", {"id_insumo": "cap-100u", "descricao": "Capacitor", "custo_unitario": 2}
    )
    return repo


def _one(rows, **match):
    [row] = [r for r in rows if all(r[k] == v for k, v in match.items())]
    return row


def test_config_starts_with_spreadsheet_values(repo):
    values = {r["parametro"]: r["valor"] for r in repo.list_records("config")}
    assert values[PARAM_HORA_ENG] == "120"
    assert values[PARAM_HORA_REPARO] == "100"
    assert values["Garantia padrão (meses)"] == "3"


def test_config_defaults_are_not_restored_after_deletion(tmp_path):
    db = ProfessionalRepository(tmp_path / "p.db")
    row = _one(db.list_records("config"), parametro=PARAM_HORA_ENG)
    db.delete_record("config", row["pk"])
    db.close()

    db = ProfessionalRepository(tmp_path / "p.db")
    names = [r["parametro"] for r in db.list_records("config")]
    db.close()
    assert PARAM_HORA_ENG not in names


def test_choice_values_are_enforced(base):
    with pytest.raises(ValueError, match="Tipo inválido"):
        base.create_record("clients", {"cliente_id": "cli-2", "nome": "X", "tipo": "PF"})


def test_reference_must_exist(base):
    with pytest.raises(ValueError, match="ID Cliente CLI-9 não está cadastrado"):
        base.create_record(
            "projects",
            {"projeto_id": "PRJ-1", "cliente_id": "cli-9", "frente": "Eletrônica industrial"},
        )


def test_project_costs_use_bom_and_labor_rate(base):
    base.create_record(
        "projects",
        {
            "projeto_id": "prj-1",
            "cliente_id": "cli-1",
            "frente": "Eletrônica industrial",
            "vout": 24,
            "iout": 2.5,
            "horas": 10,
        },
    )
    base.create_record(
        "bom", {"bom_id": "b-1", "projeto_id": "PRJ-1", "id_insumo": "RES-10K", "quantidade": 4}
    )
    base.create_record(
        "bom",
        {
            "bom_id": "b-2",
            "projeto_id": "PRJ-1",
            "id_insumo": "CAP-100U",
            "quantidade": 2,
            "custo_aplicado": 3,
        },
    )

    project = _one(base.list_records("projects"), projeto_id="PRJ-1")
    assert project["pout"] == 60
    assert project["custo_bom"] == pytest.approx(4 * 0.5 + 2 * 3)  # override aplicado
    assert project["custo_eng"] == 10 * 120  # Eletrônica industrial usa a hora de engenharia
    assert project["custo_base"] == pytest.approx(1200 + 8)


def test_os_costs_sum_labor_items_and_outros(base):
    base.create_record(
        "os",
        {
            "os_id": "os-1",
            "cliente_id": "cli-1",
            "frente": "Elétrica residencial/comercial",
            "horas": 2,
            "outros_custos": 50,
        },
    )
    base.create_record(
        "os_items", {"item_id": "i-1", "os_id": "OS-1", "id_insumo": "RES-10K", "quantidade": 10}
    )

    row = _one(base.list_records("os"), os_id="OS-1")
    assert row["custo_mao_obra"] == 2 * 95  # Elétrica usa a hora de serviço elétrico
    assert row["custo_pecas"] == pytest.approx(5)
    assert row["custo_total"] == pytest.approx(190 + 5 + 50)
    assert row["garantia"] == 3


def test_reparo_rate_applies_to_electronics_os(base):
    base.create_record(
        "os", {"os_id": "os-2", "frente": "Eletrônica industrial", "horas": 1}
    )
    row = _one(base.list_records("os"), os_id="OS-2")
    assert row["custo_mao_obra"] == 100
    assert PARAM_HORA_ELETRICO != PARAM_HORA_REPARO


def test_os_item_needs_existing_os(base):
    with pytest.raises(ValueError, match="ID OS OS-404 não está cadastrado"):
        base.create_record("os_items", {"item_id": "i-9", "os_id": "os-404", "quantidade": 1})


def test_material_in_bom_blocks_its_deletion(base):
    base.create_record("projects", {"projeto_id": "prj-2", "cliente_id": "cli-1"})
    base.create_record(
        "bom", {"bom_id": "b-9", "projeto_id": "prj-2", "id_insumo": "res-10k", "quantidade": 1}
    )
    material = _one(base.list_records("materials"), id_insumo="RES-10K")
    with pytest.raises(ValueError, match="em uso"):
        base.delete_record("materials", material["pk"])


def test_client_with_project_cannot_be_deleted(base):
    base.create_record("projects", {"projeto_id": "prj-3", "cliente_id": "cli-1"})
    client = _one(base.list_records("clients"), cliente_id="CLI-1")
    with pytest.raises(ValueError, match="em uso"):
        base.delete_record("clients", client["pk"])


def test_calculated_fields_are_not_stored(base):
    cols = {r[1] for r in base.conn.execute("PRAGMA table_info(projeto)")}
    assert "custo_base" not in cols
    assert "pout" not in cols
