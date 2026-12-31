from openpyxl import load_workbook

import pytest

from partiu.adapters.professional_export import SHEETS, export_workbook
from partiu.adapters.professional_repository import ProfessionalRepository
from partiu.domain.cadastros import CLIENT_FIELDS
from partiu.domain.painel import INDICATORS


@pytest.fixture
def repo(tmp_path):
    db = ProfessionalRepository(tmp_path / "partiu-professional.db")
    db.create_record("clients", {"cliente_id": "cli-1", "nome": "Ana Lima", "tipo": "Pessoa física"})
    db.create_record("materials", {"id_insumo": "res-1", "descricao": "Resistor", "custo_unitario": 0.5})
    db.create_record(
        "projects",
        {"projeto_id": "p-1", "cliente_id": "cli-1", "frente": "Eletrônica industrial",
         "vout": 24, "iout": 2.5, "horas": 10},
    )
    db.create_record("bom", {"bom_id": "b-1", "projeto_id": "p-1", "id_insumo": "res-1", "quantidade": 4})
    yield db
    db.close()


def _sheet_rows(workbook, name):
    return [list(row) for row in workbook[name].iter_rows(values_only=True)]


def test_workbook_has_one_sheet_per_registry(repo, tmp_path):
    path = tmp_path / "out.xlsx"
    export_workbook(repo, path)
    workbook = load_workbook(path)
    assert workbook.sheetnames == [name for name, _ in SHEETS] + ["Painel"]


def test_headers_use_field_labels(repo, tmp_path):
    path = tmp_path / "out.xlsx"
    export_workbook(repo, path)
    headers = _sheet_rows(load_workbook(path), "Clientes")[0]
    assert headers == [f.label for f in CLIENT_FIELDS]


def test_records_and_calculated_values_are_exported(repo, tmp_path):
    path = tmp_path / "out.xlsx"
    export_workbook(repo, path)
    workbook = load_workbook(path)

    clients = _sheet_rows(workbook, "Clientes")
    assert clients[1][0] == "CLI-1"
    assert clients[1][1] == "Pessoa física"

    projects = _sheet_rows(workbook, "Projetos")
    headers = projects[0]
    row = dict(zip(headers, projects[1]))
    assert row["Pout calculada (W)"] == 60
    assert row["Custo BOM (R$)"] == 2
    assert row["Custo base (R$)"] == 1202


def test_painel_sheet_matches_dashboard(repo, tmp_path):
    path = tmp_path / "out.xlsx"
    export_workbook(repo, path)
    rows = _sheet_rows(load_workbook(path), "Painel")
    assert rows[0] == ["Indicador", "Valor"]
    assert [r[0] for r in rows[1:]] == [i.label for i in INDICATORS]
