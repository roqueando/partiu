"""Field definitions and validation rules for the Professional registries."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,39}$")

ENGINEERING_FRENTE = "Eletrônica industrial"
ELECTRICAL_FRENTE = "Elétrica residencial/comercial"
FRENTES = (ENGINEERING_FRENTE, ELECTRICAL_FRENTE)

CLIENT_TYPES = (
    "Pessoa física",
    "Pessoa jurídica",
    "Condomínio",
    "Órgão público",
    "Outro",
)

SERVICE_CATEGORIES = (
    "Projeto",
    "Desenvolvimento",
    "Reparo",
    "Instalação",
    "Manutenção",
    "Inspeção",
    "Diagnóstico",
    "Outro",
)

MATERIAL_CATEGORIES = (
    "Semicondutor",
    "Passivo",
    "Magnético",
    "PCB",
    "Conector",
    "Proteção",
    "Fio/cabo",
    "Disjuntor",
    "DR/DPS",
    "Eletroduto/canaleta",
    "Caixa/quadro",
    "Ferramenta",
    "Consumível",
    "Serviço terceiro",
    "Outro",
)


@dataclass(frozen=True)
class Field:
    """One column of a registry.

    ``kind`` is:

    - ``text``: free text.
    - ``id``: business key, unique and immutable after creation.
    - ``ref``: business ID of another registry (``target``), checked on save.
    - ``number``: numeric, optionally with a ``minimum``.
    - ``date``: ISO ``AAAA-MM-DD``.
    - ``choice``: one of ``options``, as in the spreadsheet dropdowns.
    - ``calc``: computed on read, never stored.
    """

    name: str
    label: str
    kind: str = "text"
    required: bool = False
    minimum: float | None = None
    maximum: float | None = None
    options: tuple[str, ...] = ()
    target: str = ""


CONFIG_FIELDS: tuple[Field, ...] = (
    Field("parametro", "Parâmetro", "id"),
    Field("valor", "Valor", required=True),
    Field("descricao", "Descrição"),
)

CLIENT_FIELDS: tuple[Field, ...] = (
    Field("cliente_id", "ID Cliente", "id"),
    Field("tipo", "Tipo", "choice", options=CLIENT_TYPES),
    Field("nome", "Nome / razão social", required=True),
    Field("cpf_cnpj", "CPF/CNPJ"),
    Field("contato", "Contato"),
    Field("email", "E-mail"),
    Field("telefone", "Telefone/WhatsApp"),
    Field("endereco", "Endereço"),
    Field("cidade_uf", "Cidade/UF"),
    Field("cep", "CEP"),
    Field("condicao_pagamento", "Condição de pagamento"),
    Field("observacoes", "Observações"),
)

SERVICE_FIELDS: tuple[Field, ...] = (
    Field("codigo", "Código", "id"),
    Field("frente", "Frente", "choice", options=(*FRENTES, "Ambas")),
    Field("categoria", "Categoria", "choice", options=SERVICE_CATEGORIES),
    Field("servico_padrao", "Serviço padrão", required=True),
    Field("unidade", "Unidade"),
    Field("horas_referencia", "Horas de referência", "number", minimum=0),
    Field("entregaveis", "Observações / entregáveis"),
)

MATERIAL_FIELDS: tuple[Field, ...] = (
    Field("id_insumo", "ID Insumo", "id"),
    Field("categoria", "Categoria", "choice", options=MATERIAL_CATEGORIES),
    Field("descricao", "Descrição", required=True),
    Field("mpn", "Especificação / MPN"),
    Field("unidade", "Unidade"),
    Field("custo_unitario", "Custo unitário", "number", minimum=0),
    Field("fornecedor", "Fornecedor"),
    Field("link", "Link / referência"),
    Field("data_cotacao", "Data da cotação", "date"),
    Field("estoque_atual", "Estoque atual", "number", minimum=0),
    Field("estoque_minimo", "Estoque mínimo", "number", minimum=0),
    Field("localizacao", "Localização"),
    Field("observacoes", "Observações"),
)


def key_field(fields: tuple[Field, ...]) -> Field:
    return next(f for f in fields if f.kind == "id")


def normalize_id(raw: Any, label: str) -> str:
    code = _text(raw).upper()
    if not code:
        raise ValueError(f"{label} é obrigatório.")
    if not _ID_RE.match(code):
        raise ValueError(
            f"{label} deve ter só letras, números, '.', '_' ou '-' (até 40 caracteres)."
        )
    return code


def parse_number(
    raw: Any,
    label: str,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float | None:
    if raw is None or _text(raw) == "":
        return None
    if isinstance(raw, bool):
        raise ValueError(f"{label} deve ser um número.")
    if isinstance(raw, (int, float)):
        number = float(raw)
    else:
        try:
            number = float(_text(raw).replace(",", "."))
        except ValueError:
            raise ValueError(f"{label} deve ser um número.") from None
    if not math.isfinite(number):
        raise ValueError(f"{label} deve ser um número.")
    if minimum is not None and number < minimum:
        raise ValueError(f"{label} não pode ser menor que {minimum:g}.")
    if maximum is not None and number > maximum:
        raise ValueError(f"{label} não pode ser maior que {maximum:g}.")
    return number


def parse_date(raw: Any, label: str) -> str | None:
    text = _text(raw)
    if not text:
        return None
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise ValueError(f"{label} deve estar no formato AAAA-MM-DD.") from None


def validate(fields: tuple[Field, ...], data: dict[str, Any]) -> dict[str, Any]:
    """Return the cleaned stored values; raise ValueError on the first problem."""
    values: dict[str, Any] = {}
    for field in fields:
        if field.kind == "calc":
            continue
        raw = data.get(field.name)
        if field.kind == "id":
            values[field.name] = normalize_id(raw, field.label)
        elif field.kind == "ref":
            if _text(raw):
                values[field.name] = normalize_id(raw, field.label)
            elif field.required:
                raise ValueError(f"{field.label} é obrigatório.")
            else:
                values[field.name] = None
        elif field.kind == "number":
            value = parse_number(raw, field.label, field.minimum, field.maximum)
            if field.required and value is None:
                raise ValueError(f"{field.label} é obrigatório.")
            values[field.name] = value
        elif field.kind == "date":
            values[field.name] = parse_date(raw, field.label)
        elif field.kind == "choice":
            text = _text(raw)
            if not text:
                if field.required:
                    raise ValueError(f"{field.label} é obrigatório.")
                values[field.name] = None
                continue
            if text not in field.options:
                raise ValueError(
                    f"{field.label} inválido. Use uma das opções: {', '.join(field.options)}."
                )
            values[field.name] = text
        else:
            text = _text(raw)
            if field.required and not text:
                raise ValueError(f"{field.label} é obrigatório.")
            values[field.name] = text or None
    return values


def _text(raw: Any) -> str:
    return "" if raw is None else str(raw).strip()
