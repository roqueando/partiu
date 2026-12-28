"""Painel workspace: the eight indicators, zero until the other workspaces have data."""

from __future__ import annotations

from datetime import date
from tkinter import filedialog, messagebox, ttk

from ...domain.painel import INDICATORS
from ..formatting import format_brl
from ..pdf_report import render_dashboard_pdf

COLUMNS = 4


class PainelView(ttk.Frame):
    def __init__(self, parent, repo):
        super().__init__(parent, padding=12)
        self.repo = repo
        self._labels: dict[str, tuple[ttk.Label, bool]] = {}

        ttk.Label(self, text="Painel", font=("", 14, "bold")).pack(anchor="w")
        ttk.Label(
            self,
            text="Os indicadores são calculados a partir dos orçamentos, projetos e OS.",
            foreground="#777",
        ).pack(anchor="w", pady=(0, 8))

        grid = ttk.Frame(self)
        grid.pack(fill="both", expand=True)
        for index, indicator in enumerate(INDICATORS):
            card = ttk.LabelFrame(grid, text=indicator.label, padding=10)
            card.grid(
                row=index // COLUMNS, column=index % COLUMNS, sticky="nsew", padx=4, pady=4
            )
            value = ttk.Label(card, text="", font=("", 16, "bold"))
            value.pack(anchor="w")
            self._labels[indicator.key] = (value, indicator.amount)

        for column in range(COLUMNS):
            grid.columnconfigure(column, weight=1, uniform="card")
        for row in range(len(INDICATORS) // COLUMNS):
            grid.rowconfigure(row, weight=1)

        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(8, 0))
        ttk.Button(actions, text="Gerar relatório PDF…", command=self.save_report).pack(side="left")
        ttk.Button(actions, text="Atualizar", command=self.refresh).pack(side="right")
        self.refresh()

    def refresh(self) -> None:
        values = self.repo.dashboard()
        for key, (label, amount) in self._labels.items():
            value = values.get(key, 0)
            label.configure(text=format_brl(value) if amount else str(int(value)))

    def save_report(self) -> None:
        destination = filedialog.asksaveasfilename(
            title="Gerar relatório do painel",
            defaultextension=".pdf",
            initialfile="painel.pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not destination:
            return
        try:
            render_dashboard_pdf(
                destination, self.repo.dashboard(), self.repo.company_info(), date.today()
            )
        except OSError as exc:
            messagebox.showerror("Relatório", f"Não foi possível salvar o PDF:\n{exc}")
            return
        messagebox.showinfo("Relatório", f"Relatório PDF gerado em:\n{destination}")
