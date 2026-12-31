"""Main tkinter application window."""

from __future__ import annotations

import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .. import APP_NAME, __version__
from ..adapters.persistence import EDITION_PROFESSIONAL, EDITION_STANDARD, get_database_file
from ..adapters.professional_export import export_workbook
from .tools import TOOLS
from .views.cadastros import CadastrosView
from .views.detail import PartDetailView
from .views.empresa import EmpresaView
from .views.locations import LocationsView
from .views.painel import PainelView
from .views.orcamentos import OrcamentosView
from .views.parts import PartsView
from .views.projetos import ProjetosView
from .views.reparos import ReparosView
from .views.stock import StockView
from .views.workspace import WorkspacePlaceholder
from .workspaces import WORKSPACES

STANDARD_NAV: list[tuple[str, str]] = [
    ("parts", "Parts"),
    ("stock", "Stock Items"),
    ("locations", "Stock Locations"),
]


class PartiuApp(tk.Tk):
    """The Partiu main window: sidebar navigation + content area."""

    def __init__(
        self,
        db,
        data_dir: Path,
        settings=None,
        mouser=None,
        edition: str = EDITION_STANDARD,
        professional=None,
    ):
        super().__init__()
        self.db = db
        self.data_dir = data_dir
        self.settings = settings
        self.mouser = mouser
        self.edition = edition
        self.professional = professional

        self.title("Partiu - Edição Padrão")
        if edition == EDITION_PROFESSIONAL:
            self.title("Partiu - Edição Profissional")
        self.geometry("980x620")
        self.minsize(760, 480)

        if edition == EDITION_PROFESSIONAL:
            self._nav_items = [(ws.key, ws.label) for ws in WORKSPACES]
        else:
            self._nav_items = STANDARD_NAV

        self._views: dict[str, ttk.Frame] = {}
        self._build_ui()
        self.show_view(self._nav_items[0][0])

    # ------------------------------------------------------------ UI building

    def _build_ui(self) -> None:
        self._build_menubar()

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)

        sidebar = ttk.Frame(container, width=180, padding=8)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ttk.Label(sidebar, text=APP_NAME.title(), font=("", 16, "bold")).pack(
            anchor="w", pady=(0, 8)
        )
        version_text = f"v{__version__}"
        if self.edition == EDITION_PROFESSIONAL:
            version_text += " · Edição Profissional"
        ttk.Label(sidebar, text=version_text, foreground="#777").pack(
            anchor="w", pady=(0, 12)
        )

        self._nav_buttons: dict[str, ttk.Button] = {}
        for key, label in self._nav_items:
            btn = ttk.Button(
                sidebar, text=label, command=lambda k=key: self.show_view(k)
            )
            btn.pack(fill="x", pady=2)
            self._nav_buttons[key] = btn

        ttk.Separator(sidebar).pack(fill="x", pady=12)
        ttk.Button(sidebar, text="Exportar banco de dados...", command=self.export_database).pack(
            fill="x", pady=2
        )
        if self.professional is not None:
            ttk.Button(sidebar, text="Exportar planilha...", command=self.export_workbook).pack(
                fill="x", pady=2
            )

        self.content = ttk.Frame(container)
        self.content.pack(side="left", fill="both", expand=True)

        self.status = ttk.Label(self, text="Pronto", anchor="w", relief="sunken")
        self.status.pack(side="bottom", fill="x")

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # --------------------------------------------------------------- menubar

    def _build_menubar(self) -> None:
        menubar = tk.Menu(self)
        tools_menu = tk.Menu(menubar, tearoff=0)
        for tool in TOOLS:
            tools_menu.add_command(
                label=tool.label, command=lambda t=tool: self.open_tool(t.id)
            )
        menubar.add_cascade(label="Ferramentas", menu=tools_menu)
        self.config(menu=menubar)

    # ---------------------------------------------------------------- views

    def show_view(self, key: str) -> None:
        for name, btn in self._nav_buttons.items():
            state = ["pressed"] if name == key else ["!pressed"]
            btn.state(state)

        view = self._views.get(key)
        if view is None:
            view = self._create_view(key)
            if view is None:
                return
            self._views[key] = view
        elif isinstance(view, PainelView):
            view.refresh()

        for child in self.content.winfo_children():
            child.pack_forget()
        view.pack(fill="both", expand=True)

    def _create_view(self, key: str) -> ttk.Frame | None:
        if key == "parts":
            return PartsView(self.content, self.db, on_status=self._set_status)
        if key == "stock":
            return StockView(self.content, self.db, on_status=self._set_status)
        if key == "locations":
            return LocationsView(self.content, self.db, on_status=self._set_status)
        if key == "cadastros" and self.professional is not None:
            return CadastrosView(self.content, self.professional, on_status=self._set_status)
        if key == "painel" and self.professional is not None:
            return PainelView(self.content, self.professional)
        if key == "projetos" and self.professional is not None:
            return ProjetosView(self.content, self.professional, on_status=self._set_status)
        if key == "reparos" and self.professional is not None:
            return ReparosView(self.content, self.professional, on_status=self._set_status)
        if key == "orcamentos" and self.professional is not None:
            return OrcamentosView(self.content, self.professional, on_status=self._set_status)
        if key == "empresa" and self.professional is not None:
            return EmpresaView(self.content, self.professional)
        for workspace in WORKSPACES:
            if workspace.key == key:
                return WorkspacePlaceholder(self.content, workspace)
        return None

    def _set_status(self, message: str) -> None:
        self.status.configure(text=message)

    # ---------------------------------------------------------------- tools

    def open_tool(self, tool_id: str) -> None:
        for tool in TOOLS:
            if tool.id == tool_id:
                tool.launch(self, self.db, self._search_inventory, self._open_part)
                return

    def _search_inventory(self, term: str) -> None:
        self.show_view("parts")
        parts_view = self._views.get("parts")
        if parts_view is not None:
            parts_view.set_search(term)

    def _open_part(self, pk: int) -> None:
        """Open the detail window for an inventory part (used by tools)."""
        PartDetailView(self, self.db, pk)

    # -------------------------------------------------------------- actions

    def export_database(self) -> None:
        db_path = get_database_file(self.data_dir, self.edition)
        if not db_path.exists():
            messagebox.showerror("Exportação", "Arquivo de banco de dados não foi encontrado.")
            return

        destination = filedialog.asksaveasfilename(
            title="Exportar banco de dados",
            defaultextension=".db",
            initialfile="partiu.db",
            filetypes=[("SQLite database", "*.db *.sqlite3"), ("All files", "*.*")],
        )
        if not destination:
            return

        try:
            shutil.copy2(db_path, destination)
        except OSError as exc:
            messagebox.showerror("Exportação", f"Exportação falhou:\n{exc}")
            return

        messagebox.showinfo("Exportação", f"Banco de dados exportado para:\n{destination}")

    def export_workbook(self) -> None:
        destination = filedialog.asksaveasfilename(
            title="Exportar planilha",
            defaultextension=".xlsx",
            initialfile="partiu-professional.xlsx",
            filetypes=[("Planilha Excel", "*.xlsx")],
        )
        if not destination:
            return

        try:
            export_workbook(self.professional, destination)
        except OSError as exc:
            messagebox.showerror("Exportar planilha", f"Exportação falhou:\n{exc}")
            return

        messagebox.showinfo("Exportar planilha", f"Planilha exportada para:\n{destination}")

    def on_close(self) -> None:
        self.destroy()
