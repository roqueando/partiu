"""SQLite storage for the Professional workspaces (Cadastros, Projetos, Reparos, Orçamentos, Painel)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from ..domain.cadastros import (
    CLIENT_FIELDS,
    CONFIG_FIELDS,
    MATERIAL_FIELDS,
    SERVICE_FIELDS,
    Field,
    key_field,
    validate,
)
from ..domain.orcamento import (
    BUDGET_FIELDS,
    BUDGET_ITEM_FIELDS,
    BUDGET_PARAMS,
    budget_labor_parameter,
    budget_outputs,
)
from ..domain.painel import INDICATORS
from ..domain.empresa import COMPANY_FIELDS, DEFAULT_COMPANY_NAME, validate_company
from ..domain.parametros import (
    DEFAULT_PARAMETERS,
    PARAM_GARANTIA,
    os_labor_parameter,
    project_labor_parameter,
)
from ..domain.projetos import (
    BOM_FIELDS,
    PROJECT_FIELDS,
    line_total,
    project_outputs,
    unit_cost,
)
from ..domain.reparos import CHECK_FIELDS, OS_FIELDS, OS_ITEM_FIELDS, os_outputs

SCHEMA = """
CREATE TABLE IF NOT EXISTS app_meta (
    chave TEXT PRIMARY KEY,
    valor TEXT
);
"""

#: registry name -> (table, fields)
REGISTRIES: dict[str, tuple[str, tuple[Field, ...]]] = {
    "config": ("config_parameter", CONFIG_FIELDS),
    "clients": ("client", CLIENT_FIELDS),
    "services": ("service", SERVICE_FIELDS),
    "materials": ("material", MATERIAL_FIELDS),
    "projects": ("projeto", PROJECT_FIELDS),
    "bom": ("bom_item", BOM_FIELDS),
    "budgets": ("orcamento", BUDGET_FIELDS),
    "budget_items": ("item_orcamento", BUDGET_ITEM_FIELDS),
    "os": ("os_reparo", OS_FIELDS),
    "os_items": ("os_item", OS_ITEM_FIELDS),
    "checks": ("check_eletrica", CHECK_FIELDS),
}

#: indicator source -> table, for the sources that are not budgets
INDICATOR_SOURCES: dict[str, str] = {
    "projeto": "projeto",
    "os": "os_reparo",
}

#: registry name -> ((table, column), ...) that reference its business ID.
#: A record found in any of them cannot be deleted.
REFERENCES: dict[str, tuple[tuple[str, str], ...]] = {
    "clients": (
        ("projeto", "cliente_id"),
        ("os_reparo", "cliente_id"),
        ("check_eletrica", "cliente_id"),
        ("orcamento", "cliente_id"),
    ),
    "materials": (
        ("bom_item", "id_insumo"),
        ("os_item", "id_insumo"),
        ("item_orcamento", "id_insumo"),
    ),
    "projects": (("bom_item", "projeto_id"),),
    "budgets": (
        ("projeto", "id_orcamento"),
        ("os_reparo", "id_orcamento"),
        ("item_orcamento", "orcamento_id"),
    ),
    "os": (("os_item", "os_id"),),
}

#: outputs that are fractions, kept with more decimals than money values
_PERCENT_OUTPUTS = {"overhead", "contingencia", "tributos", "margem_alvo", "margem_final"}


def _column_type(field: Field) -> str:
    return "REAL" if field.kind == "number" else "TEXT"


def _table_sql(table: str, fields: tuple[Field, ...]) -> str:
    columns = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
    for field in fields:
        if field.kind == "calc":
            continue
        if field.kind == "id":
            columns.append(f"{field.name} TEXT NOT NULL UNIQUE")
        else:
            columns.append(f"{field.name} {_column_type(field)}")
    return f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(columns)})"


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), 2)


def _round_outputs(outputs: dict[str, Any]) -> dict[str, Any]:
    rounded: dict[str, Any] = {}
    for key, value in outputs.items():
        if isinstance(value, float):
            digits = 4 if key in _PERCENT_OUTPUTS else 2
            value = round(value, digits)
        rounded[key] = value
    return rounded


class ProfessionalRepository:
    """CRUD and calculations for the Professional database."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        for table, fields in REGISTRIES.values():
            self.conn.execute(_table_sql(table, fields))
            self._ensure_columns(table, fields)
        columns = ", ".join(f"{f.name} TEXT" for f in COMPANY_FIELDS)
        self.conn.execute(
            f"CREATE TABLE IF NOT EXISTS empresa (id INTEGER PRIMARY KEY CHECK (id = 1), {columns})"
        )
        self._ensure_columns("empresa", COMPANY_FIELDS)
        self.conn.execute(
            "INSERT OR IGNORE INTO empresa (id, nome) VALUES (1, ?)", (DEFAULT_COMPANY_NAME,)
        )
        self._seed_parameters()
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def _ensure_columns(self, table: str, fields: tuple[Field, ...]) -> None:
        existing = {row[1] for row in self.conn.execute(f"PRAGMA table_info({table})")}
        for field in fields:
            if field.kind == "calc" or field.name in existing:
                continue
            column_type = "TEXT" if field.kind == "id" else _column_type(field)
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {field.name} {column_type}")

    def _seed_parameters(self) -> None:
        """Insert the spreadsheet's starting CONFIG values, once per database."""
        if self.conn.execute("SELECT 1 FROM app_meta WHERE chave = 'seed_config'").fetchone():
            return
        with self.conn:
            self.conn.executemany(
                "INSERT OR IGNORE INTO config_parameter (parametro, valor, descricao)"
                " VALUES (?, ?, ?)",
                DEFAULT_PARAMETERS,
            )
            self.conn.execute(
                "INSERT OR REPLACE INTO app_meta (chave, valor) VALUES ('seed_config', '1')"
            )

    # ------------------------------------------------------------ dashboard

    def dashboard(self) -> dict[str, float]:
        """Return the value of every Painel indicator, keyed by ``Indicator.key``."""
        rows_by_source: dict[str, list[dict[str, Any]]] = {}
        result: dict[str, float] = {}
        for indicator in INDICATORS:
            if indicator.source not in rows_by_source:
                rows_by_source[indicator.source] = self._status_rows(indicator.source)
            matching = [
                row for row in rows_by_source[indicator.source]
                if row["status"] in indicator.statuses
            ]
            if indicator.amount:
                result[indicator.key] = sum(row.get("preco_final") or 0 for row in matching)
            else:
                result[indicator.key] = len(matching)
        return result

    def _status_rows(self, source: str) -> list[dict[str, Any]]:
        if source == "orcamento":
            return self.list_records("budgets")
        table = INDICATOR_SOURCES[source]
        return [dict(row) for row in self.conn.execute(f"SELECT status FROM {table}")]

    # ------------------------------------------------------------- registries

    def list_records(self, registry: str, search: str | None = None) -> list[dict[str, Any]]:
        table, fields = REGISTRIES[registry]
        columns = [f.name for f in fields if f.kind != "calc"]
        query = f"SELECT id AS pk, {', '.join(columns)} FROM {table}"
        params: list[Any] = []
        if search:
            query += " WHERE " + " OR ".join(f"{c} LIKE ?" for c in columns)
            params = [f"%{search}%"] * len(columns)
        query += f" ORDER BY {key_field(fields).name}"
        rows = [dict(row) for row in self.conn.execute(query, params).fetchall()]
        self._derive(registry, rows)
        return rows

    def create_record(self, registry: str, data: dict[str, Any]) -> None:
        table, fields = REGISTRIES[registry]
        values = validate(fields, data)
        self._check_references(fields, values)
        columns = list(values)
        sql = (
            f"INSERT INTO {table} ({', '.join(columns)})"
            f" VALUES ({', '.join('?' * len(columns))})"
        )
        key = key_field(fields)
        try:
            with self.conn:
                self.conn.execute(sql, [values[c] for c in columns])
        except sqlite3.IntegrityError:
            raise ValueError(
                f"Já existe um registro com {key.label} {values[key.name]}."
            ) from None

    def update_record(self, registry: str, pk: int, data: dict[str, Any]) -> None:
        table, fields = REGISTRIES[registry]
        values = validate(fields, data)
        self._check_references(fields, values)
        values.pop(key_field(fields).name)  # o ID de negócio não muda após criado
        assignments = ", ".join(f"{c} = ?" for c in values)
        with self.conn:
            self.conn.execute(
                f"UPDATE {table} SET {assignments} WHERE id = ?",
                [*values.values(), pk],
            )

    def delete_record(self, registry: str, pk: int) -> None:
        table, fields = REGISTRIES[registry]
        key = key_field(fields)
        row = self.conn.execute(
            f"SELECT {key.name} FROM {table} WHERE id = ?", (pk,)
        ).fetchone()
        if row is None:
            return
        code = row[key.name]
        for ref_table, ref_column in REFERENCES.get(registry, ()):
            used = self.conn.execute(
                f"SELECT COUNT(*) FROM {ref_table} WHERE {ref_column} = ?", (code,)
            ).fetchone()[0]
            if used:
                raise ValueError(
                    f"{key.label} {code} está em uso e não pode ser excluído."
                    " Remova primeiro os registros que o usam."
                )
        with self.conn:
            self.conn.execute(f"DELETE FROM {table} WHERE id = ?", (pk,))

    def _check_references(self, fields: tuple[Field, ...], values: dict[str, Any]) -> None:
        for field in fields:
            code = values.get(field.name)
            if field.kind != "ref" or not code:
                continue
            table, target_fields = REGISTRIES[field.target]
            target_key = key_field(target_fields).name
            found = self.conn.execute(
                f"SELECT 1 FROM {table} WHERE {target_key} = ?", (code,)
            ).fetchone()
            if found is None:
                raise ValueError(f"{field.label} {code} não está cadastrado.")

    def budget_items(self, orcamento_id: str) -> list[dict[str, Any]]:
        code = (orcamento_id or "").strip().upper()
        return [
            row for row in self.list_records("budget_items")
            if row["orcamento_id"] == code
        ]

    def company_info(self) -> dict[str, Any]:
        """The company identification printed on the reports."""
        row = self.conn.execute("SELECT * FROM empresa WHERE id = 1").fetchone()
        return {field.name: row[field.name] for field in COMPANY_FIELDS}

    def save_company(self, data: dict[str, Any]) -> None:
        values = validate_company(data)
        assignments = ", ".join(f"{name} = ?" for name in values)
        with self.conn:
            self.conn.execute(
                f"UPDATE empresa SET {assignments} WHERE id = 1", list(values.values())
            )

    # ------------------------------------------------------------- proposal

    def proposal(self, orcamento_id: str) -> dict[str, Any] | None:
        """Return the data of the proposal sheet for one budget, or None."""
        code = (orcamento_id or "").strip().upper()
        budget = next(
            (row for row in self.list_records("budgets") if row["orcamento_id"] == code),
            None,
        )
        if budget is None:
            return None
        client = self.conn.execute(
            "SELECT nome FROM client WHERE cliente_id = ?", (budget["cliente_id"],)
        ).fetchone()
        return {**budget, "cliente_nome": client["nome"] if client else ""}

    # ------------------------------------------------------- derived values

    def _config_number(self, name: str) -> float | None:
        row = self.conn.execute(
            "SELECT valor FROM config_parameter WHERE parametro = ?", (name,)
        ).fetchone()
        if row is None:
            return None
        try:
            return float(str(row["valor"]).replace(",", "."))
        except ValueError:
            return None

    def _derive(self, registry: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        if registry in ("bom", "os_items"):
            self._derive_items(rows)
        elif registry == "budget_items":
            self._derive_budget_items(rows)
        elif registry == "projects":
            bom_totals = self._totals_by(self.list_records("bom"), "projeto_id")
            rates: dict[str, float | None] = {}
            for row in rows:
                name = project_labor_parameter(row["frente"])
                if name not in rates:
                    rates[name] = self._config_number(name)
                outputs = project_outputs(
                    row, rates[name], bom_totals.get(row["projeto_id"], 0.0)
                )
                row.update(_round_outputs(outputs))
        elif registry == "os":
            item_totals = self._totals_by(self.list_records("os_items"), "os_id")
            warranty = self._config_number(PARAM_GARANTIA)
            rates = {}
            for row in rows:
                name = os_labor_parameter(row["frente"])
                if name not in rates:
                    rates[name] = self._config_number(name)
                outputs = os_outputs(
                    row,
                    rates[name],
                    item_totals.get(row["os_id"], 0.0),
                    warranty,
                )
                row.update(_round_outputs(outputs))
        elif registry == "budgets":
            self._derive_budgets(rows)

    def _material_costs(self) -> dict[str, float | None]:
        return {
            row["id_insumo"]: row["custo_unitario"]
            for row in self.conn.execute("SELECT id_insumo, custo_unitario FROM material")
        }

    def _derive_items(self, rows: list[dict[str, Any]]) -> None:
        catalog = self._material_costs()
        for row in rows:
            row["custo_catalogo"] = _round(catalog.get(row.get("id_insumo")))
            total = line_total(
                row["quantidade"],
                unit_cost(row["custo_catalogo"], row["custo_aplicado"]),
            )
            row["custo_total"] = _round(total)

    def _derive_budget_items(self, rows: list[dict[str, Any]]) -> None:
        catalog = self._material_costs()
        budgets = {
            row["orcamento_id"]: row
            for row in self.conn.execute("SELECT orcamento_id, frente, modalidade FROM orcamento")
        }
        rates: dict[str, float | None] = {}
        for row in rows:
            if row["categoria"] == "Mão de obra":
                budget = budgets.get(row["orcamento_id"])
                name = budget_labor_parameter(
                    budget["frente"] if budget else None,
                    budget["modalidade"] if budget else None,
                )
                if name not in rates:
                    rates[name] = self._config_number(name)
                suggested = rates[name]
            else:
                suggested = catalog.get(row.get("id_insumo")) if row.get("id_insumo") else None
            row["custo_sugerido"] = _round(suggested)
            total = line_total(
                row["quantidade"],
                unit_cost(row["custo_sugerido"], row["custo_aplicado"]),
            )
            row["custo_total"] = _round(total)

    def _derive_budgets(self, rows: list[dict[str, Any]]) -> None:
        totals: dict[tuple[str, str], float] = {}
        for item in self.list_records("budget_items"):
            if item["custo_total"] is None or item["categoria"] is None:
                continue
            key = (item["orcamento_id"], item["categoria"])
            totals[key] = totals.get(key, 0.0) + item["custo_total"]
        params = {name: self._config_number(name) for name in BUDGET_PARAMS}
        for row in rows:
            category_totals = {
                category: value
                for (budget_id, category), value in totals.items()
                if budget_id == row["orcamento_id"]
            }
            row.update(_round_outputs(budget_outputs(row, category_totals, params)))

    @staticmethod
    def _totals_by(rows: list[dict[str, Any]], column: str) -> dict[str, float]:
        totals: dict[str, float] = {}
        for row in rows:
            if row.get("custo_total") is None:
                continue
            totals[row[column]] = totals.get(row[column], 0.0) + row["custo_total"]
        return totals
