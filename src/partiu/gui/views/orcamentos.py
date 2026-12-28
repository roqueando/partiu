"""Orçamentos workspace: budgets, their items and the budget PDF report."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from ...domain.orcamento import BUDGET_FIELDS, BUDGET_ITEM_FIELDS
from ..formatting import format_brl
from ..pdf_report import render_budget_pdf
from .cadastros import RegistryView


class BudgetsView(RegistryView):
    title = "Orçamentos"
    singular = "Orçamento"
    registry = "budgets"
    field_defs = BUDGET_FIELDS
    columns = [
        ("orcamento_id", "ID", 100),
        ("cliente_id", "Cliente", 90),
        ("frente", "Frente", 160),
        ("modalidade", "Modalidade", 150),
        ("status", "Status", 120),
        ("preco_final", "Preço final", 100),
        ("validade_ate", "Validade até", 100),
    ]


class BudgetItemsView(RegistryView):
    title = "Itens do orçamento"
    singular = "Item do orçamento"
    registry = "budget_items"
    field_defs = BUDGET_ITEM_FIELDS
    columns = [
        ("item_id", "ID", 90),
        ("orcamento_id", "Orçamento", 100),
        ("categoria", "Categoria", 120),
        ("id_insumo", "Insumo", 100),
        ("quantidade", "Qtd", 60),
        ("custo_total", "Custo total", 100),
    ]


class ReportView(ttk.Frame):
    def __init__(self, parent, db):
        super().__init__(parent, padding=12)
        self.db = db
        self._budget: dict | None = None

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="ID do orçamento").pack(side="left")
        self.code = ttk.Entry(top, width=20)
        self.code.pack(side="left", padx=6)
        self.code.bind("<Return>", lambda _e: self.load())
        ttk.Button(top, text="Carregar", command=self.load).pack(side="left")

        self._include_costs = tk.BooleanVar(master=self, value=False)
        ttk.Checkbutton(
            self,
            text="Incluir composição de custos (uso interno)",
            variable=self._include_costs,
        ).pack(anchor="w", pady=(8, 0))
        ttk.Button(self, text="Gerar PDF do orçamento…", command=self.save).pack(
            anchor="w", pady=(8, 0)
        )

        self.details = ttk.Label(self, text="Digite o ID e clique em Carregar.", justify="left")
        self.details.pack(anchor="w", pady=12)

    def load(self) -> None:
        self._budget = self.db.proposal(self.code.get())
        if self._budget is None:
            self.details.configure(text="Orçamento não encontrado.")
            return
        p = self._budget
        price = format_brl(p["preco_final"]) if p["preco_final"] is not None else "—"
        self.details.configure(
            text="\n".join(
                [
                    f"Cliente: {p['cliente_nome']}",
                    f"Frente: {p['frente'] or ''}    Modalidade: {p['modalidade'] or ''}",
                    f"Status: {p['status'] or ''}",
                    f"Emissão: {p['data_emissao'] or ''}    Validade até: {p['validade_ate'] or ''}",
                    "",
                    f"Preço final: {price}",
                ]
            )
        )

    def save(self) -> None:
        if self._budget is None:
            self.load()
        if self._budget is None:
            messagebox.showinfo("Orçamento", "Carregue um orçamento válido primeiro.")
            return
        code = self._budget["orcamento_id"]
        destination = filedialog.asksaveasfilename(
            title="Gerar PDF do orçamento",
            defaultextension=".pdf",
            initialfile=f"orcamento-{code}.pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not destination:
            return
        try:
            render_budget_pdf(
                destination,
                self._budget,
                self.db.budget_items(code),
                self.db.company_info(),
                include_costs=bool(self._include_costs.get()),
                today=date.today(),
            )
        except OSError as exc:
            messagebox.showerror("Orçamento", f"Não foi possível salvar o PDF:\n{exc}")
            return
        messagebox.showinfo("Orçamento", f"PDF gerado em:\n{destination}")


class OrcamentosView(ttk.Frame):
    def __init__(self, parent, db, on_status: Callable[[str], None] | None = None):
        super().__init__(parent)
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=4, pady=4)
        notebook.add(BudgetsView(notebook, db, on_status=on_status), text="Orçamentos")
        notebook.add(BudgetItemsView(notebook, db, on_status=on_status), text="Itens")
        notebook.add(ReportView(notebook, db), text="Relatório PDF")
