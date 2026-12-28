import pytest

from partiu.domain.empresa import normalize_cep, normalize_cnpj, validate_company


def test_valid_numeric_cnpj_is_masked():
    assert normalize_cnpj("11222333000181") == "11.222.333/0001-81"
    assert normalize_cnpj("11.222.333/0001-81") == "11.222.333/0001-81"


def test_wrong_check_digits_are_rejected():
    with pytest.raises(ValueError, match="dígitos verificadores"):
        normalize_cnpj("11222333000182")


def test_cnpj_needs_fourteen_characters():
    with pytest.raises(ValueError, match="14 caracteres"):
        normalize_cnpj("1122233")


def test_alphanumeric_cnpj_is_accepted_when_check_digits_match():
    base = "12ABC34501DE"
    weights1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    weights2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    def dv(code, weights):
        remainder = sum((ord(c) - 48) * w for c, w in zip(code, weights)) % 11
        return 0 if remainder < 2 else 11 - remainder

    first = dv(base, weights1)
    second = dv(base + str(first), weights2)
    code = f"{base}{first}{second}"
    assert normalize_cnpj(code).replace(".", "").replace("/", "").replace("-", "") == code


def test_cep_is_masked_and_checked():
    assert normalize_cep("01310100") == "01310-100"
    with pytest.raises(ValueError, match="8 dígitos"):
        normalize_cep("0131")


def test_company_validation_formats_and_requires_name():
    values = validate_company({"nome": " DELLNI ", "cnpj": "11222333000181", "cep": "01310100"})
    assert values["nome"] == "DELLNI"
    assert values["cnpj"] == "11.222.333/0001-81"
    assert values["cep"] == "01310-100"
    with pytest.raises(ValueError, match="Nome fantasia é obrigatório"):
        validate_company({"nome": "  "})
