"""Company identification printed on the reports (name, CNPJ, address, contacts)."""

from __future__ import annotations

import re
from typing import Any

from .cadastros import Field, validate

DEFAULT_COMPANY_NAME = "DELLNI Soluções"

COMPANY_FIELDS: tuple[Field, ...] = (
    Field("nome", "Nome fantasia", required=True),
    Field("razao_social", "Razão social"),
    Field("cnpj", "CNPJ"),
    Field("inscricao_estadual", "Inscrição estadual"),
    Field("endereco", "Endereço"),
    Field("cidade_uf", "Cidade/UF"),
    Field("cep", "CEP"),
    Field("telefone", "Telefone"),
    Field("email", "E-mail"),
    Field("site", "Site"),
    Field("responsavel", "Responsável / contato"),
)

_CNPJ_CHARS = re.compile(r"^[A-Z0-9]{12}\d{2}$")


def _cnpj_check_digit(base: str, weights: list[int]) -> int:
    # ASCII value minus 48 gives the digit for '0'-'9' and the letter value for 'A'-'Z'.
    total = sum((ord(char) - 48) * weight for char, weight in zip(base, weights))
    remainder = total % 11
    return 0 if remainder < 2 else 11 - remainder


def normalize_cnpj(raw: str) -> str:
    """Validate a CNPJ (numeric or alphanumeric format) and return it masked."""
    code = re.sub(r"[.\-/\s]", "", raw).upper()
    if len(code) != 14 or not _CNPJ_CHARS.match(code):
        raise ValueError("CNPJ deve ter 14 caracteres (letras e números).")
    first = _cnpj_check_digit(code[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = _cnpj_check_digit(code[:12] + str(first), [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    if code[12:] != f"{first}{second}":
        raise ValueError("CNPJ inválido (dígitos verificadores não conferem).")
    return f"{code[:2]}.{code[2:5]}.{code[5:8]}/{code[8:12]}-{code[12:]}"


def normalize_cep(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 8:
        raise ValueError("CEP deve ter 8 dígitos.")
    return f"{digits[:5]}-{digits[5:]}"


def validate_company(data: dict[str, Any]) -> dict[str, Any]:
    values = validate(COMPANY_FIELDS, data)
    if values.get("cnpj"):
        values["cnpj"] = normalize_cnpj(values["cnpj"])
    if values.get("cep"):
        values["cep"] = normalize_cep(values["cep"])
    return values
