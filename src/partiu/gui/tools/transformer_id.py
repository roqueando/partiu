"""Transformer identification dialog (GUI).

The user measures the self-inductance of each winding (LCR meter), says how
many windings there are, and picks the primary. The dialog returns the turns
ratio of every winding, the voltage each one gives for the input voltage, and
— when the wire gauge (AWG) is informed — the current and power capacity.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ...domain.engineering.eseries import parse_si
from ...domain.engineering.transformer import AWG_WIRES
from ...domain.engineering.transformer_id import Winding, identify, ratio_label

#: Maximum number of windings the dialog accepts.
_MAX_WINDINGS = 6

#: Choice shown in the AWG combobox when the gauge is unknown.
_NO_AWG = "—"
_AWG_CHOICES = [_NO_AWG, *(str(wire[0]) for wire in AWG_WIRES)]


def _fmt_opt(value: float | None, unit: str) -> str:
    return "—" if value is None else f"{value:.4g} {unit}"


class TransformerIdDialog(tk.Toplevel):
    """Inputs: winding count, inductances, AWG and primary. Output: ratios and limits."""

    def __init__(self, master, search_inventory: Callable[[str], None] | None = None):
        super().__init__(master)
        self.title("Identificar transformador")
        self.transient(master)

        self._search_inventory = search_inventory or (lambda _term: None)

        self._count_var = tk.StringVar(value="2")
        self._vin_var = tk.StringVar(value="220")
        self._primary_var = tk.IntVar(value=0)
        self._l_vars = [tk.StringVar(value="") for _ in range(_MAX_WINDINGS)]
        self._awg_vars = [tk.StringVar(value=_NO_AWG) for _ in range(_MAX_WINDINGS)]
        self._rows: list[list[tk.Widget]] = []

        self._kind_out = tk.StringVar(value="")
        self._reason_out = tk.StringVar(value="")
        self._power_out = tk.StringVar(value="")
        self._error_var = tk.StringVar(value="")

        self._build_ui()
        self._set_count(2)
        self._load_example()
        self._calculate()

    # ------------------------------------------------------------ UI building

    def _build_ui(self) -> None:
        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)

        top = ttk.Frame(body)
        top.pack(fill="x")

        ttk.Label(top, text="Nº de bobinas").grid(row=0, column=0, sticky="w", padx=(0, 8))
        count = ttk.Spinbox(
            top, from_=2, to=_MAX_WINDINGS, width=5, textvariable=self._count_var,
            state="readonly",
        )
        count.grid(row=0, column=1, sticky="w")

        ttk.Label(top, text="Tensão de entrada Vin (V)").grid(row=0, column=2, sticky="w", padx=(20, 8))
        vin_entry = ttk.Entry(top, textvariable=self._vin_var, width=10)
        vin_entry.grid(row=0, column=3, sticky="w")
        vin_entry.bind("<Return>", lambda _e: self._calculate())

        inputs = ttk.LabelFrame(body, text="Bobinas medidas", padding=10)
        inputs.pack(fill="x", pady=(10, 0))

        for col, title in enumerate(("Primário", "Bobina", "Indutância (L)", "AWG (opcional)")):
            ttk.Label(inputs, text=title, font=("", 9, "bold")).grid(
                row=0, column=col, sticky="w", padx=(0, 12), pady=(0, 4)
            )

        for index in range(_MAX_WINDINGS):
            radio = ttk.Radiobutton(inputs, value=index, variable=self._primary_var)
            name = ttk.Label(inputs, text=f"Bobina {index + 1}")
            l_entry = ttk.Entry(inputs, textvariable=self._l_vars[index], width=14)
            awg = ttk.Combobox(
                inputs, textvariable=self._awg_vars[index], values=_AWG_CHOICES,
                state="readonly", width=12,
            )
            widgets = [radio, name, l_entry, awg]
            for col, widget in enumerate(widgets):
                widget.grid(row=index + 1, column=col, sticky="w", padx=(0, 12), pady=2)
            l_entry.bind("<Return>", lambda _e: self._calculate())
            self._rows.append(widgets)

        ttk.Label(
            inputs,
            text="Ex.: 1, 100µ, 4.7m, 22n (prefixo SI opcional, unidade H ignorada)\n"
                 "AWG: informe o fio de cada bobina para calcular corrente e potência",
            foreground="#777", justify="left",
        ).grid(row=_MAX_WINDINGS + 1, column=0, columnspan=4, sticky="w", pady=(8, 0))

        ttk.Button(body, text="Calcular", command=self._calculate).pack(anchor="w", pady=(10, 0))

        ttk.Label(body, textvariable=self._error_var, foreground="#c00",
                  wraplength=620, justify="left").pack(anchor="w", pady=(6, 0))

        results = ttk.LabelFrame(body, text="Resultado", padding=10)
        results.pack(fill="both", expand=True, pady=(10, 0))

        ttk.Label(results, text="Tipo sugerido").grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Label(results, textvariable=self._kind_out, font=("", 12, "bold")).grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(results, textvariable=self._reason_out, foreground="#555",
                  wraplength=560, justify="left").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(2, 8)
        )

        columns = ("winding", "ratio", "voltage", "current", "power")
        self._tree = ttk.Treeview(results, columns=columns, show="headings", height=6)
        for col, (heading, width) in zip(
            columns,
            (("Bobina", 110), ("Np : Ns", 100), ("Tensão (V)", 100),
             ("I máx (A)", 100), ("Potência (VA)", 120)),
        ):
            self._tree.heading(col, text=heading)
            self._tree.column(col, width=width, anchor="w")
        self._tree.grid(row=2, column=0, columnspan=2, sticky="nsew")

        ttk.Label(results, text="Potência máxima estimada").grid(row=3, column=0, sticky="w", pady=(10, 0))
        ttk.Label(results, textvariable=self._power_out, font=("", 10, "bold")).grid(
            row=3, column=1, sticky="w", pady=(10, 0)
        )

        ttk.Button(results, text="Find in inventory…", command=self._find_in_inventory).grid(
            row=4, column=0, sticky="w", pady=(12, 0)
        )
        ttk.Button(results, text="Close", command=self.destroy).grid(
            row=4, column=1, sticky="e", pady=(12, 0)
        )

        self._count_var.trace_add("write", lambda *_args: self._sync_count())
        self._primary_var.trace_add("write", lambda *_args: self._calculate())

    def _load_example(self) -> None:
        self._l_vars[0].set("1")
        self._l_vars[1].set("250m")
        self._awg_vars[0].set("20")
        self._awg_vars[1].set("20")

    # ----------------------------------------------------------- row handling

    def _sync_count(self) -> None:
        try:
            count = int(self._count_var.get())
        except ValueError:
            return
        if 2 <= count <= _MAX_WINDINGS:
            self._set_count(count)

    def _set_count(self, count: int) -> None:
        count = max(2, min(_MAX_WINDINGS, count))
        for index, widgets in enumerate(self._rows):
            for widget in widgets:
                if index < count:
                    widget.grid()
                else:
                    widget.grid_remove()
        if self._primary_var.get() >= count:
            self._primary_var.set(0)
        self._calculate()

    # -------------------------------------------------------------- calculate

    def _calculate(self) -> None:
        self._error_var.set("")
        self._tree.delete(*self._tree.get_children())
        self._kind_out.set("")
        self._reason_out.set("")
        self._power_out.set("")

        count = int(self._count_var.get())
        try:
            vin = parse_si(self._vin_var.get().strip())
        except ValueError:
            self._error_var.set(f"Tensão inválida: {self._vin_var.get()!r}")
            return

        windings: list[Winding] = []
        for index in range(count):
            raw = self._l_vars[index].get().strip()
            if not raw:
                self._error_var.set(f"Informe a indutância da Bobina {index + 1}")
                return
            try:
                inductance = parse_si(raw)
            except ValueError:
                self._error_var.set(f"Indutância inválida na Bobina {index + 1}: {raw!r}")
                return
            awg_text = self._awg_vars[index].get()
            awg = None if awg_text == _NO_AWG else int(awg_text)
            windings.append(Winding(name=f"Bobina {index + 1}", inductance=inductance, awg=awg))

        try:
            result = identify(windings, primary=self._primary_var.get(), vin=vin)
        except ValueError as exc:
            self._error_var.set(str(exc))
            return

        self._kind_out.set(result.kind)
        self._reason_out.set(result.kind_reason)
        for winding in result.windings:
            name = winding.name + (" (primário)" if winding.is_primary else "")
            self._tree.insert(
                "", "end",
                values=(
                    name,
                    ratio_label(winding.turns_ratio),
                    f"{winding.voltage:.4g}",
                    _fmt_opt(winding.imax, "A"),
                    _fmt_opt(winding.power, "VA"),
                ),
            )
        if result.max_power is None:
            self._power_out.set("informe o AWG de todas as bobinas")
        else:
            self._power_out.set(
                f"{result.max_power:.4g} VA   (corrente no primário: {result.primary_current:.4g} A)"
            )

    # ---------------------------------------------------------------- actions

    def _find_in_inventory(self) -> None:
        self._search_inventory("transformer")


def launch(master, db, search_inventory: Callable[[str], None] | None = None, open_part: Callable[[int], None] | None = None) -> None:
    """Open the transformer identification dialog.

    ``db`` and ``open_part`` are accepted for a uniform tool signature but are
    unused (the "Find in inventory" action is delegated to
    ``search_inventory``).
    """
    TransformerIdDialog(master, search_inventory=search_inventory)
