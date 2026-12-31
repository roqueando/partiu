import pytest

from partiu.domain.cadastros import (
    CLIENT_FIELDS,
    CONFIG_FIELDS,
    MATERIAL_FIELDS,
    normalize_id,
    parse_date,
    parse_number,
    validate,
)


def test_id_is_trimmed_and_uppercased():
    assert normalize_id("  cli-001 ", "ID Cliente") == "CLI-001"


@pytest.mark.parametrize("bad", ["", "   ", "CLI 001", "ção", "-X", "A" * 41])
def test_invalid_id_is_rejected(bad):
    with pytest.raises(ValueError):
        normalize_id(bad, "ID Cliente")


def test_number_accepts_comma_decimal_and_blank():
    assert parse_number("12,5", "Custo") == 12.5
    assert parse_number("", "Custo") is None


def test_number_rejects_text_negative_and_nan():
    with pytest.raises(ValueError):
        parse_number("abc", "Custo")
    with pytest.raises(ValueError):
        parse_number("-1", "Custo", minimum=0)
    with pytest.raises(ValueError):
        parse_number("nan", "Custo")


def test_date_must_be_iso():
    assert parse_date("2026-03-01", "Data") == "2026-03-01"
    assert parse_date("", "Data") is None
    with pytest.raises(ValueError):
        parse_date("01/03/2026", "Data")


def test_validate_requires_key_and_required_fields():
    with pytest.raises(ValueError, match="ID Cliente é obrigatório"):
        validate(CLIENT_FIELDS, {"nome": "Ana"})
    with pytest.raises(ValueError, match="Nome / razão social é obrigatório"):
        validate(CLIENT_FIELDS, {"cliente_id": "CLI-1", "nome": "  "})


def test_validate_returns_cleaned_values():
    values = validate(
        MATERIAL_FIELDS,
        {"id_insumo": "res-10k", "descricao": " Resistor ", "custo_unitario": "0,25"},
    )
    assert values["id_insumo"] == "RES-10K"
    assert values["descricao"] == "Resistor"
    assert values["custo_unitario"] == 0.25
    assert values["mpn"] is None


def test_config_value_is_required():
    with pytest.raises(ValueError, match="Valor é obrigatório"):
        validate(CONFIG_FIELDS, {"parametro": "OVERHEAD", "valor": ""})
