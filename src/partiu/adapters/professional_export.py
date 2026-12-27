"""Export the Professional database to a spreadsheet, one sheet per registry."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from ..domain.painel import INDICATORS
from .professional_repository import REGISTRIES, ProfessionalRepository

#: sheet name -> registry, in the order of the spreadsheet's tabs
SHEETS: tuple[tuple[str, str], ...] = (
    ("Parâmetros", "config"),
    ("Clientes", "clients"),
    ("Serviços", "services"),
    ("Materiais", "materials"),
    ("Projetos", "projects"),
    ("BOM", "bom"),
    ("Orçamentos", "budgets"),
    ("Itens do orçamento", "budget_items"),
    ("Ordens de serviço", "os"),
    ("Itens de OS", "os_items"),
    ("Checklist elétrico", "checks"),
)

_MIN_WIDTH = 12
_MAX_WIDTH = 40


def export_workbook(repo: ProfessionalRepository, path: Path | str) -> None:
    """Write every registry, with its calculated columns, to an .xlsx file."""
    workbook = Workbook()
    workbook.remove(workbook.active)

    for sheet_name, registry in SHEETS:
        _write_registry(workbook, sheet_name, repo, registry)
    _write_dashboard(workbook, repo)

    workbook.save(str(path))


def _write_registry(
    workbook: Workbook, sheet_name: str, repo: ProfessionalRepository, registry: str
) -> None:
    _, fields = REGISTRIES[registry]
    sheet = workbook.create_sheet(sheet_name)
    headers = [field.label for field in fields]
    sheet.append(headers)
    for row in repo.list_records(registry):
        sheet.append([row.get(field.name) for field in fields])
    _finish(sheet, headers)


def _write_dashboard(workbook: Workbook, repo: ProfessionalRepository) -> None:
    values = repo.dashboard()
    sheet = workbook.create_sheet("Painel")
    headers = ["Indicador", "Valor"]
    sheet.append(headers)
    for indicator in INDICATORS:
        sheet.append([indicator.label, round(values.get(indicator.key, 0), 2)])
    _finish(sheet, headers)


def _finish(sheet, headers: list[str]) -> None:
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = "A2"
    for index, header in enumerate(headers, start=1):
        longest = max(
            [len(str(header))]
            + [len(str(cell.value)) for cell in sheet[get_column_letter(index)][1:] if cell.value is not None]
        )
        width = min(max(longest + 2, _MIN_WIDTH), _MAX_WIDTH)
        sheet.column_dimensions[get_column_letter(index)].width = width
