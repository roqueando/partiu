"""RCD snubber tab for the Flyback DCM dialog.

Reads the converter results (Ipk, L1, n, Vout, Vin max, f) and sizes the clamp.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ...domain.engineering.snubber import SnubberParams, rcd_clamp, calc_snubber

_INPUTS = [
    ("vsnu_pct", "Vsnu (%)", "% a mais", "30"),
    ("llk_pct", "Indutância de dispersão", "% de L1", "2"),
    ("ripple", "Ondulação do snubber", "% de vsnu", "5"),
]

_RESULTS = [
    #("Vr", "Tensão refletida (n·Vout)", "V"),
    ("Vsnu", "Tensão de snubber (vsnu)", "V"),
   # ("E_lk", "Energia de dispersão por ciclo", "J"),
    ("P_R", "Potência no resistor do snubber", "W"),
    ("R", "Resistor do snubber (R)", "Ω"),
    ("C", "Capacitor do snubber (C)", "F"),
    ("dV", "Ondulação de vsnu", "V"),
    #("Vds_pico", "Vds de pico (Vin max + vsnu)", "V"),
    #("V_diodo", "Tensão reversa do diodo do snubber", "V"),
]

_PREFIXES = [(1e-12, "p"), (1e-9, "n"), (1e-6, "µ"), (1e-3, "m"), (1.0, ""), (1e3, "k"), (1e6, "M")]


def _si(value: float, unit: str) -> str:
    if value == 0:
        return f"0 {unit}"
    magnitude = abs(value)
    for factor, prefix in _PREFIXES:
        if magnitude < factor * 1000:
            return f"{value / factor:.4g} {prefix}{unit}"
    return f"{value:.4g} {unit}"


class SnubberTab(ttk.Frame):
    def __init__(self, notebook):
        super().__init__(notebook, padding=12)
        notebook.add(self, text="Cálculo de Snubber")

        self._in_vars: dict[str, tk.StringVar] = {}
        self._out_vars: dict[str, tk.StringVar] = {}
        self._error = tk.StringVar(value="")
        self._conv: dict | None = None
        self._context = None

        inputs = ttk.LabelFrame(self, text="Parâmetros do Snubber", padding=10)
        inputs.pack(side="left", fill="y", padx=(0, 12))
        for row, (key, label, unit, default) in enumerate(_INPUTS):
            ttk.Label(inputs, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
            var = tk.StringVar(value=default)
            ttk.Entry(inputs, textvariable=var, width=10).grid(row=row, column=1, sticky="w", pady=3)
            ttk.Label(inputs, text=unit).grid(row=row, column=2, sticky="w", padx=(4, 0), pady=3)
            self._in_vars[key] = var
        ttk.Button(inputs, text="Calcular", command=self._recalculate).grid(
            row=len(_INPUTS), column=0, columnspan=3, sticky="ew", pady=(8, 0)
        )
        ttk.Label(
            inputs,
            text=(
                "Usa Ipk, L1, n, Vout, Vin max e f\n"
                "da aba Flyback DCM. vsnu/Vr entre 1,5\n"
                "e 2 é o ponto de partida típico."
            ),
            foreground="#777",
            justify="left",
        ).grid(row=len(_INPUTS) + 1, column=0, columnspan=3, sticky="w", pady=(8, 0))

        results = ttk.LabelFrame(self, text="Resultados", padding=10)
        results.pack(side="left", fill="both", expand=True)
        for row, (key, label, unit) in enumerate(_RESULTS):
            ttk.Label(results, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=1)
            var = tk.StringVar(value="")
            ttk.Label(results, textvariable=var, font=("", 11, "bold")).grid(
                row=row, column=1, sticky="w", pady=1
            )
            self._out_vars[key] = var
        ttk.Label(results, textvariable=self._error, foreground="#c00", wraplength=420,
                  justify="left").grid(row=len(_RESULTS), column=0, columnspan=2,
                                       sticky="w", pady=(8, 0))

    def refresh(self, conv: dict, vin: float, vout: float, vin_max: float, freq: float) -> None:
        """Take new converter results and recompute the clamp."""
        self._conv = conv
        self._context = (vout, vin, vin_max, freq)
        self._recalculate()

    def _recalculate(self) -> None:
        self._error.set("")
        if self._conv is None or self._context is None:
            return
        try:
            vsnu_pct = float(self._in_vars["vsnu_pct"].get().replace(",", ".")) / 100
            llk_pct = float(self._in_vars["llk_pct"].get().replace(",", "."))
            ripple = float(self._in_vars["ripple"].get().replace(",", ".")) / 100
        except ValueError:
            self._error.set("Todos os campos do snubber devem ser numéricos.")
            return

        vout, vin, vin_max, freq = self._context
        conv = self._conv

        llk = conv["L1"] * llk_pct / 100
        try:

            result = rcd_clamp(
                ipk=conv["IL1_max"],
                llk=llk,
                n=conv["n"],
                vout=vout,
                vin=vin,
                vin_max=vin_max,
                vsnu_pct=vsnu_pct,
                freq=freq,
                ripple=ripple,
                vds_max=conv["Vds_max_vinmax"]
            )
        except ValueError as exc:
            self._error.set(str(exc))
            for var in self._out_vars.values():
                var.set("")
            return

        units = {"Vr": "V", "Vsnu": "V", "dV": "V", "Vds_pico": "V", "V_diodo": "V",
                 "E_lk": "J", "P_R": "W", "R": "Ω", "C": "F"}
        for key, _label, _unit in _RESULTS:
            self._out_vars[key].set(_si(result[key], units[key]))
