"""Pre-sizing calculators for DC-DC converters and SPWM inverters."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk
from typing import Any

from ...domain import calculadoras
from ..formatting import format_number


@dataclass(frozen=True)
class CalcInput:
    key: str
    label: str
    default: Any
    choices: tuple[str, ...] = ()


class CalculatorView(ttk.Frame):
    inputs: tuple[CalcInput, ...] = ()
    outputs: tuple[tuple[str, str], ...] = ()

    def __init__(self, parent):
        super().__init__(parent, padding=8)
        form = ttk.LabelFrame(self, text="Entradas", padding=8)
        form.pack(side="left", fill="y", padx=(0, 8))
        results = ttk.LabelFrame(self, text="Resultados estimados", padding=8)
        results.pack(side="left", fill="both", expand=True)

        self._inputs: dict[str, tuple[CalcInput, tk.StringVar]] = {}
        for row, spec in enumerate(self.inputs):
            ttk.Label(form, text=spec.label).grid(
                row=row, column=0, sticky="w", padx=(0, 8), pady=2
            )
            var = tk.StringVar(value=str(spec.default))
            if spec.choices:
                widget = ttk.Combobox(
                    form, textvariable=var, values=list(spec.choices), state="readonly", width=22
                )
            else:
                widget = ttk.Entry(form, textvariable=var, width=24)
            widget.grid(row=row, column=1, sticky="ew", pady=2)
            self._inputs[spec.key] = (spec, var)

        ttk.Button(form, text="Calcular", command=self.calculate).grid(
            row=len(self.inputs), column=0, columnspan=2, sticky="e", pady=(8, 0)
        )

        self._outputs: dict[str, ttk.Label] = {}
        for row, (key, label) in enumerate(self.outputs):
            ttk.Label(results, text=label).grid(
                row=row, column=0, sticky="nw", padx=(0, 8), pady=2
            )
            value = ttk.Label(results, wraplength=380, justify="left")
            value.grid(row=row, column=1, sticky="w", pady=2)
            self._outputs[key] = value

        self.calculate()

    def compute(self, values: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def calculate(self) -> None:
        try:
            values = {key: self._read(spec, var) for key, (spec, var) in self._inputs.items()}
            results = self.compute(values)
        except ValueError as exc:
            messagebox.showerror("Cálculo", str(exc))
            return
        for key, label in self._outputs.items():
            label.configure(text=_show(results[key]))

    @staticmethod
    def _read(spec: CalcInput, var: tk.StringVar) -> Any:
        if spec.choices:
            return var.get()
        raw = var.get().strip().replace(",", ".")
        try:
            return float(raw)
        except ValueError:
            raise ValueError(f"{spec.label} deve ser um número.") from None


def _show(value: Any) -> str:
    if isinstance(value, str):
        return value
    return format_number(value, 2)


class DcDcCalculatorView(CalculatorView):
    inputs = (
        CalcInput("topologia", "Topologia", "Flyback", calculadoras.DC_TOPOLOGIES),
        CalcInput("vin_min", "Vin mín (V)", 9),
        CalcInput("vin_max", "Vin máx (V)", 14),
        CalcInput("vin_nom", "Vin nominal (V)", 12),
        CalcInput("vout", "Vout (V)", 24),
        CalcInput("iout", "Iout (A)", 2.5),
        CalcInput("eficiencia", "Eficiência alvo", 0.9),
        CalcInput("fsw", "Fsw (kHz)", 60),
        CalcInput("ripple_corrente", "Ripple corrente (fração)", 0.3),
        CalcInput("ripple_tensao", "Ripple tensão (fração)", 0.01),
        CalcInput("np_ns", "Np/Ns (Flyback)", 1),
        CalcInput("margem_vds", "Margem extra Vds", 0.3),
    )
    outputs = (
        ("potencia_saida", "Potência de saída (W)"),
        ("potencia_entrada", "Potência de entrada estimada (W)"),
        ("perdas", "Perdas estimadas (W)"),
        ("corrente_entrada_min", "Corrente média de entrada em Vin mín (A)"),
        ("duty", "Duty ideal aproximado"),
        ("esforco_vds", "Esforço Vds/Vin + margem (V)"),
        ("ripple_corrente_alvo", "Ripple de corrente alvo (A)"),
        ("indutancia_uh", "Indutância estimada (µH)"),
        ("capacitancia_uf", "Capacitância de saída estimada (µF)"),
        ("alerta", "Alerta de aplicabilidade"),
        ("observacao", "Observação"),
    )

    def compute(self, values: dict[str, Any]) -> dict[str, Any]:
        return calculadoras.dc_dc(values)


class InverterCalculatorView(CalculatorView):
    inputs = (
        CalcInput("topologia", "Topologia de saída", "Ponte completa", calculadoras.INVERTER_TOPOLOGIES),
        CalcInput("barramento", "Barramento DC disponível (V)", 170),
        CalcInput("tensao_ac", "Saída AC (V RMS)", 127),
        CalcInput("va", "Potência aparente (VA)", 500),
        CalcInput("fator_potencia", "Fator de potência", 0.9),
        CalcInput("eficiencia", "Eficiência alvo", 0.9),
        CalcInput("modulacao", "Índice de modulação (m)", 0.9),
        CalcInput("fpwm", "Frequência PWM (kHz)", 20),
        CalcInput("fout", "Frequência de saída (Hz)", 60),
        CalcInput("indutor", "Indutor do filtro (µH)", 1000),
        CalcInput("capacitor", "Capacitor do filtro (µF)", 2.2),
    )
    outputs = (
        ("potencia_ativa", "Potência ativa estimada (W)"),
        ("corrente_saida", "Corrente de saída RMS (A)"),
        ("vdc_min", "Barramento DC mínimo ideal (V)"),
        ("corrente_barramento", "Corrente média estimada no barramento (A)"),
        ("perdas", "Perdas estimadas (W)"),
        ("ressonancia_hz", "Ressonância LC ideal (Hz)"),
        ("relacao_fsw_fout", "Relação Fsw/Fout"),
        ("margem_barramento", "Margem do barramento"),
        ("checagem", "Checagem do barramento"),
    )

    def compute(self, values: dict[str, Any]) -> dict[str, Any]:
        return calculadoras.inverter(values)
