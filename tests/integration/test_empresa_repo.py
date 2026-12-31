import pytest

from partiu.adapters.professional_repository import ProfessionalRepository


@pytest.fixture
def repo(tmp_path):
    db = ProfessionalRepository(tmp_path / "partiu-professional.db")
    yield db
    db.close()


def test_company_starts_with_default_name(repo):
    info = repo.company_info()
    assert info["nome"] == "DELLNI Soluções"
    assert info["cnpj"] is None


def test_company_data_is_saved_and_formatted(repo):
    repo.save_company({
        "nome": "DELLNI Soluções",
        "razao_social": "DELLNI Soluções Ltda",
        "cnpj": "11222333000181",
        "cep": "01310100",
        "telefone": "(11) 4000-0000",
        "email": "",
    })
    info = repo.company_info()
    assert info["razao_social"] == "DELLNI Soluções Ltda"
    assert info["cnpj"] == "11.222.333/0001-81"
    assert info["cep"] == "01310-100"
    assert info["email"] is None


def test_invalid_cnpj_is_not_saved(repo):
    with pytest.raises(ValueError):
        repo.save_company({"nome": "X", "cnpj": "11222333000182"})
    assert repo.company_info()["nome"] == "DELLNI Soluções"
