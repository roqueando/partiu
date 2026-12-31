"""Company data screen: the identification printed on the PDF reports."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ...domain.empresa import COMPANY_FIELDS


class EmpresaView(ttk.Frame):
    def __init__(self, parent, db):
        super().__init__(parent, padding=12)
        self.db = db
        self._vars: dict[str, tk.StringVar] = {}

        ttk.Label(self, text="Dados da empresa", font=("", 14, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(
            self,
            text="Estes dados aparecem no cabeçalho e rodapé dos PDFs (orçamentos e painel).",
            foreground="#777",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 12))

        form = ttk.Frame(self)
        form.grid(row=2, column=0, sticky="nw")
        for row, field in enumerate(COMPANY_FIELDS):
            label = field.label + (" *" if field.required else "")
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            var = tk.StringVar()
            ttk.Entry(form, textvariable=var, width=46).grid(row=row, column=1, sticky="w", pady=3)
            self._vars[field.name] = var

        buttons = ttk.Frame(self)
        buttons.grid(row=3, column=0, sticky="w", pady=(12, 0))
        ttk.Button(buttons, text="Salvar", command=self.save).pack(side="left")
        ttk.Button(buttons, text="Recarregar", command=self.load).pack(side="left", padx=6)

        self.load()

    def load(self) -> None:
        info = self.db.company_info()
        for name, var in self._vars.items():
            var.set(info.get(name) or "")

    def save(self) -> None:
        data = {name: var.get() for name, var in self._vars.items()}
        try:
            self.db.save_company(data)
        except ValueError as exc:
            messagebox.showerror("Dados da empresa", str(exc))
            return
        self.load()
        messagebox.showinfo("Dados da empresa", "Dados salvos.")
