"""Flyback DCM converter calculator dialog (GUI).

Tabs:

* **Flyback DCM** — the converter calculator (existing behaviour).
* **Transformador HF** — high-frequency transformer design based on
  ``M2A2_calc_transf.m``; consumes the converter results from tab 1.
* **Montagem HF** — winding/assembly guide (primary/secondary parallel
  conductors, minimum wire areas, window occupancy) for the design of tab 2.
"""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ...domain.engineering.flyback import calculate, defaults, from_inductors
from ...domain.engineering import control_loop as loop
from ...domain.engineering import transformer as transf
from ...domain.engineering.transformer import design as transf_design
from .compensator_schematic import HEIGHT as SCHEMATIC_HEIGHT
from .compensator_schematic import WIDTH as SCHEMATIC_WIDTH
from .compensator_schematic import draw as draw_compensator
from .snubber import SnubberTab

#: Suggested free-text terms used by "Find in inventory" (Parts search).
_SEARCH_TERMS = {
    "inductor": "transformer",
    "mosfet": "MOSFET",
    "diode": "diode",
    "capacitor": "capacitor",
}

#: Input fields: (key, label, unit shown to the right of the entry).
_INPUT_FIELDS = [
    ("vin", "Vin (min)", "V"),
    ("vin_max", "Vin (max)", "V"),
    ("vout", "Vout", "V"),
    ("iout", "Iout", "A"),
    ("ripple", "Ripple", "%"),
    ("eta", "Eficiência (η)", "%"),
    ("duty", "Duty cycle (D)", "%"),
    ("freq", "Frequência (f)", "kHz"),
]

#: Result sections: (title, search button label, search key, [(key, label, unit)]).
#: ``unit`` of ``None`` means dimensionless (turns ratio); ``"%"`` means percentage.
_RESULT_SECTIONS = [
    (
        "Conversor DC-DC",
        "Achar indutor / transformador…",
        "inductor",
        [
            ("RL", "Resistência de Carga", "Ω"),
            ("Pout", "Potência de Saída", "W"),
            ("Pin", "Potência de Entrada", "W"),
            ("n", "Razão de espiras (n = Np/Ns)", "x"),
            ("D", "Duty cycle máx. (D, em Vin min)", "%"),
            #("D2", "Desmagnetização (D2)", "%"),
            #("D3", "Tempo ocioso (D3, deve ser > 0)", "%"),
            ("D_min", "Duty cycle em Vin max", "%"),
        ],
    ),
    (
        "Primário (L1 / MOSFET)",
        "Achar MOSFET…",
        "mosfet",
        [
            ("IL1_max", "Corrente máxima de L1", "A"),
            ("IL1_avg", "Corrente média de L1", "A"),
            ("IL1_rms", "Corrente RMS de L1", "A"),
            ("Lm", "Indutância de magnetização (Lm = L1)", "H"),
            ("Vds_max", "Vds max @ Vin", "V"),
            ("Vds_max_vinmax", "Vds max @ Vin_max", "V"),
        ],
    ),
    (
        "Secundário (L2 / Diodo)",
        "Achar diodo…",
        "diode",
        [
            ("IL2_max", "Corrente máxima de L2", "A"),
            ("IL2_avg", "Corrente média de L2", "A"),
            ("IL2_rms", "Corrente RMS de L2", "A"),
            ("L2", "Indutância de L2 (Lm / n²)", "H"),
            ("VD_max", "Tensão reversa do diodo", "V"),
        ],
    ),
    (
        "Capacitor de saída",
        "Achar capacitor…",
        "capacitor",
        [
            ("delta_Vout", "Ripple de Saída (ΔVout)", "V"),
            ("C", "Capacitância de Saída", "F"),
            ("IC_rms", "Corrente RMS do Capacitor", "A"),
        ],
    ),
]

#: Transformer tab input fields: (key, label, unit) — keys match
#: :mod:`partiu.domain.engineering.transformer` ``DEFAULTS``.
_TRANSF_INPUT_FIELDS = [
    ("kw", "Kw (util. janela)", "–"),
    ("kp", "Kp (util. primário)", "–"),
    ("jmax", "Jmax (densidade)", "A/cm²"),
    ("del_b", "DelB (ΔB)", "T"),
    ("ae", "Ae (seção núcleo)", "cm²"),
    ("aw", "Aw (janela núcleo)", "cm²"),
    ("ae_aw_use", "Ae·Aw do núcleo", "cm⁴"),
    ("aco_iso", "Área fio (com verniz)", "cm²"),
]

#: Transformer result sections: (title, [(key, label, unit)]).
#: ``unit``: ``None`` = plain number, ``"int"`` = integer, ``"bool"`` = OK/Não,
#: ``"%"`` = percentage.
_TRANSF_RESULT_SECTIONS = [
    (
        "Núcleo (Ae·Aw)",
        [
            ("AeAw", "Ae·Aw necessário", "cm⁴"),
            ("AeAw_use", "Ae·Aw do núcleo", "cm⁴"),
            ("AeAw_margin", "Margem (use/req.)", "x"),
            ("AeAw_ok", "Núcleo atende?", "bool"),
        ],
    ),
    (
        "Entreferro & espiras",
        [
            ("DelW", "Variação de energia", "J"),
            ("entreferro", "Entreferro total", "mm"),
            ("entferr_side", "Entreferro lateral", "mm"),
            ("B_gauss", "ΔB", "G"),
            ("N1", "Espiras primário (N1)", "float"),
            ("N1_int", "N1 (inteiro)", "int"),
            ("N2", "Espiras secundário (N2)", "float"),
            ("N2_int", "N2 (inteiro)", "int"),
        ],
    ),
    (
        "Fiação",
        [
            ("Awire1", "Área fio primário", "cm²"),
            ("N1cond", "Cond. paralelo prim.", "int"),
            ("Awire2", "Área fio secundário", "cm²"),
            ("N2cond", "Cond. paralelo sec.", "int"),
            ("Dia_max", "Diâmetro máx. condutor", "cm"),
        ],
    ),
    (
        "Verificação de janela",
        [
            ("UA1", "Área ocup. primário", "cm²"),
            ("UA2", "Área ocup. secundário", "cm²"),
            ("Aw_min", "Área necessária", "cm²"),
            ("Aw", "Área disponível", "cm²"),
            ("Exec", "Exec (≤ 1 = OK)", "bool_le"),
        ],
    ),
]

#: Assembly tab (Montagem HF) sections: (title, [(key, label, unit)]).
#: Values come from :func:`partiu.domain.engineering.transformer.winding_guide`.
#: ``unit``: ``"int"`` = integer, ``"raw"`` = 3 decimals (uncut ratio),
#: ``"awg"`` = gauge number, ``"bool"`` = OK/Não, ``"bool_le"`` = Exec ≤ 1.
_ASSEMBLY_SECTIONS = [
    (
        "Fio & entreferro",
        [
            ("wire_awg", "Fio recomendado", "awg"),
            ("wire_area_iso", "Área com verniz", "cm²"),
            ("wire_dia_iso", "Diâm. com verniz", "cm"),
            ("wire_imax", "Imax do fio", "A"),
            ("entreferro", "Entreferro total", "mm"),
            ("entferr_side", "Entreferro lateral", "mm"),
        ],
    ),
    (
        "Primário (N1)",
        [
            ("N1", "Espiras no primário", "int"),
            ("Awire1", "Área mínima do fio", "cm²"),
            ("N1cond_raw", "Cond. (sem arredondar)", "raw"),
            ("N1cond_area", "Cond. pela área", "int"),
            ("N1cond_rating", "Cond. pela densidade", "int"),
            ("N1cond", "Condutores a bobinar", "int"),
            ("i1_cond", "Corrente por condutor", "A"),
            ("UA1", "Área ocupada", "cm²"),
        ],
    ),
    (
        "Secundário (N2)",
        [
            ("N2", "Espiras no secundário", "int"),
            ("Awire2", "Área mínima do fio", "cm²"),
            ("N2cond_raw", "Cond. (sem arredondar)", "raw"),
            ("N2cond_area", "Cond. pela área", "int"),
            ("N2cond_rating", "Cond. pela densidade", "int"),
            ("N2cond", "Condutores a bobinar", "int"),
            ("i2_cond", "Corrente por condutor", "A"),
            ("UA2", "Área ocupada", "cm²"),
        ],
    ),
    (
        "Verificação da montagem",
        [
            ("Aw_min", "Área necessária", "cm²"),
            ("Aw", "Área disponível", "cm²"),
            ("Exec", "Exec (≤ 1 = OK)", "bool_le"),
            ("cond_ok", "Densidade de corrente", "bool"),
            ("window_ok", "Cabe na janela?", "bool"),
            ("wire_count", "Total de fios", "int"),
        ],
    ),
]

_PREFIXES = [
    (1e-9, "n"),
    (1e-6, "µ"),
    (1e-3, "m"),
    (1.0, ""),
    (1e3, "k"),
    (1e6, "M"),
]


#: Control-loop inputs: (key, label, unit, default).
_CONTROL_INPUT_FIELDS = [
    ("fc", "Cruzamento (fc)", "kHz", "6.5"),
    ("pm", "Margem de fase alvo", "°", "60"),
    ("ri", "Ganho do sensor de corrente (Ri)", "V/A", "0.2"),
    ("vref", "Referência do erro (Vref)", "V", "2.5"),
    ("rin", "Resistor de entrada (Rin)", "kΩ", "10"),
    ("esr", "ESR do capacitor de saída", "mΩ", "50"),
]

#: Compensator choices; the first one picks the simplest type that meets the target.
_CONTROL_TYPE_CHOICES = ["Recomendado", "Tipo I", "Tipo II", "Tipo III"]


def _fmt_si(value: float, unit: str) -> str:
    """Format a SI value with the closest standard prefix (µ, m, k, …)."""
    if value == 0:
        return f"0 {unit}"
    magnitude = abs(value)
    for factor, prefix in _PREFIXES:
        if magnitude < factor * 1000:
            return f"{value / factor:.4g} {prefix}{unit}"
    return f"{value:.4g} {unit}"


def _fmt(value, unit: str | None) -> str:
    if unit is None:
        return str(int(round(value)))
    if unit == "x":
        return f"{value:.1f} x"
    if unit == "%":
        return f"{value * 100:.2f} %"
    return _fmt_si(value, unit)


def _fmt_tf(value, unit: str | None) -> str:
    """Format a transformer/assembly result value.

    ``unit`` is ``None`` (plain), ``"float"``, ``"int"``, ``"raw"`` (ratio
    with 3 decimals), ``"awg"`` (gauge), ``"bool"`` (OK/Não),
    ``"bool_le"`` (Exec ≤ 1) or a literal unit string.
    """
    if unit is None:
        return f"{value:.6g}"
    if unit == "float":
        return f"{value:.4g}"
    if unit == "int":
        return str(int(round(value)))
    if unit == "raw":
        return f"{value:.3f}"
    if unit == "awg":
        return f"{int(round(value))} AWG"
    if unit == "bool":
        return "OK ✓" if value else "Não ✗"
    if unit == "bool_le":
        return f"{value:.3f}  {'OK ✓' if value <= 1 else 'Não ✗'}"
    return f"{value:.4g} {unit}"


def _schematic_values(components: dict[str, float], rin: float) -> dict[str, str]:
    """Formatted value of each compensator part, keyed as the schematic expects."""
    values = {"Rin": _fmt_si(rin, "Ω")}
    for key, value in components.items():
        values[key] = _fmt_si(value, "Ω" if key.startswith("R") else "F")
    return values


class FlybackToolDialog(tk.Toplevel):
    """Modal dialog with three tabs: converter, HF transformer, assembly."""

    def __init__(self, master, search_inventory: Callable[[str], None] | None = None):
        super().__init__(master)
        self.title("Calculador de Conversor Flyback DCM")
        self.resizable(False, False)
        self.transient(master)

        self._search_inventory = search_inventory or (lambda _term: None)
        self._in_vars: dict[str, tk.StringVar] = {}
        self._out_vars: dict[str, tk.StringVar] = {}
        self._t_in_vars: dict[str, tk.StringVar] = {}
        self._t_out_vars: dict[str, tk.StringVar] = {}
        self._a_out_vars: dict[str, tk.StringVar] = {}
        self._conv_result: dict | None = None
        self._t_result: dict | None = None
        self._guide: dict | None = None
        self._c_in_vars: dict[str, tk.StringVar] = {}
        self._c_out_vars: dict[str, tk.StringVar] = {}
        self._c_type_var = tk.StringVar(value=_CONTROL_TYPE_CHOICES[0])
        self._c_detail_var = tk.StringVar(value="")
        self._c_reason_var = tk.StringVar(value="")
        self._c_warn_var = tk.StringVar(value="")
        self._c_error_var = tk.StringVar(value="")

        self._build_ui()
        self.grab_set()
        self._calculate()

    # ------------------------------------------------------------ UI building

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self._build_calculator_tab(notebook)
        self._build_transformer_tab(notebook)
        self._build_assembly_tab(notebook)
        self._build_control_tab(notebook)
        self._snubber = SnubberTab(notebook)

    # ---------------------------------------------------------------- tab 1

    def _build_calculator_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=12)
        notebook.add(tab, text="Conversor Flyback DCM")

        # ---- inputs (left) ----
        inputs = ttk.LabelFrame(tab, text="Parâmetros do conversor", padding=10)
        inputs.pack(side="left", fill="y", padx=(0, 12))

        defaults_ = defaults()
        self._in_entries: dict[str, ttk.Entry] = {}
        for i, (key, label, unit) in enumerate(_INPUT_FIELDS):
            ttk.Label(inputs, text=label).grid(
                row=i, column=0, sticky="w", padx=(0, 8), pady=3
            )
            var = tk.StringVar(value=str(defaults_[key]))
            entry = ttk.Entry(inputs, textvariable=var, width=10)
            entry.grid(row=i, column=1, sticky="w", pady=3)
            self._in_entries[key] = entry
            ttk.Label(inputs, text=unit).grid(
                row=i, column=2, sticky="w", padx=(4, 0), pady=3
            )
            self._in_vars[key] = var

        row = len(_INPUT_FIELDS)
        self._use_inductors = tk.BooleanVar(master=self, value=False)
        ttk.Checkbutton(
            inputs,
            text="Usar L1/L2 informados",
            variable=self._use_inductors,
            command=self._toggle_inductor_mode,
        ).grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._l_vars: dict[str, tk.StringVar] = {}
        self._l_entries: dict[str, ttk.Entry] = {}
        for offset, (key, label) in enumerate(
            (("l1", "L1 (primário)"), ("l2", "L2 (secundário)")), start=1
        ):
            r = row + offset
            ttk.Label(inputs, text=label).grid(
                row=r, column=0, sticky="w", padx=(0, 8), pady=3
            )
            var = tk.StringVar()
            entry = ttk.Entry(inputs, textvariable=var, width=12, state="readonly")
            entry.grid(row=r, column=1, sticky="w", pady=3)
            ttk.Label(inputs, text="µH").grid(
                row=r, column=2, sticky="w", padx=(4, 0), pady=3
            )
            self._l_vars[key] = var
            self._l_entries[key] = entry
        row += 3

        ttk.Button(inputs, text="Calcular", command=self._calculate).grid(
            row=row, column=0, columnspan=3, sticky="ew", pady=(8, 0)
        )
        ttk.Label(
            inputs,
            text="Com L1/L2 fixos o duty é recalculado\ncom a energia dos indutores.",
            foreground="#777",
            justify="left",
        ).grid(row=row + 1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._conv_note_var = tk.StringVar(value="")
        ttk.Label(
            inputs,
            textvariable=self._conv_note_var,
            foreground="#b60",
            justify="left",
            wraplength=230,
        ).grid(row=row + 2, column=0, columnspan=3, sticky="w", pady=(6, 0))

        # ---- results (right) --
        results = ttk.Frame(tab)
        results.pack(side="left", fill="both", expand=True)
        results.columnconfigure(0, weight=1)
        results.columnconfigure(1, weight=1)

        for index, (sec_title, btn_label, search_key, fields) in enumerate(_RESULT_SECTIONS):
            grid_row, grid_col = divmod(index, 2)
            frame = ttk.LabelFrame(results, text=sec_title, padding=8)
            frame.grid(
                row=grid_row,
                column=grid_col,
                sticky="nsew",
                padx=(0 if grid_col == 0 else 8, 0),
                pady=(0, 8),
            )

            for row, (key, label, unit) in enumerate(fields):
                ttk.Label(frame, text=label).grid(
                    row=row, column=0, sticky="w", padx=(0, 16), pady=1
                )
                var = tk.StringVar(value="")
                ttk.Label(frame, textvariable=var, font=("", 11, "bold")).grid(
                    row=row, column=1, sticky="w", pady=1
                )
                self._out_vars[key] = var

            ttk.Button(
                frame,
                text=btn_label,
                command=lambda k=search_key: self._search_inventory(_SEARCH_TERMS[k]),
            ).grid(row=len(fields), column=0, columnspan=2, sticky="w", pady=(6, 0))

        ttk.Button(results, text="Close", command=self.destroy).grid(
            row=2, column=0, columnspan=2, sticky="e", pady=(4, 0)
        )

    # ---------------------------------------------------------------- tab 2

    def _build_transformer_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=12)
        notebook.add(tab, text="Transformador HF")

        # ---- calculations row (inputs left, results right) ----
        top = ttk.Frame(tab)
        top.pack(fill="both", expand=True)

        # ---- inputs (left) ----
        inputs = ttk.LabelFrame(top, text="Parâmetros do transformador", padding=10)
        inputs.pack(side="left", fill="y", padx=(0, 12))

        t_defaults = transf.defaults()
        for i, (key, label, unit) in enumerate(_TRANSF_INPUT_FIELDS):
            ttk.Label(inputs, text=label).grid(
                row=i, column=0, sticky="w", padx=(0, 8), pady=3
            )
            var = tk.StringVar(value=str(t_defaults[key]))
            ttk.Entry(inputs, textvariable=var, width=10).grid(
                row=i, column=1, sticky="w", pady=3
            )
            ttk.Label(inputs, text=unit).grid(
                row=i, column=2, sticky="w", padx=(4, 0), pady=3
            )
            self._t_in_vars[key] = var

        ttk.Button(inputs, text="Calculate", command=self._calculate).grid(
            row=len(_TRANSF_INPUT_FIELDS), column=0, columnspan=3,
            sticky="ew", pady=(8, 0),
        )
        ttk.Label(
            inputs,
            text=(
                "Os dados do conversor (D, Vin, IL1_rms,\n"
                "IL1_max, IL2_rms, Pin, f, n) são os da\n"
                "tab Flyback DCM — calcule lá primeiro."
            ),
            foreground="#777",
            justify="left",
        ).grid(
            row=len(_TRANSF_INPUT_FIELDS) + 1, column=0, columnspan=3,
            sticky="w", pady=(8, 0),
        )

        # ---- results (right) --
        results = ttk.Frame(top)
        results.pack(side="left", fill="both", expand=True)
        results.columnconfigure(0, weight=1)
        results.columnconfigure(1, weight=1)

        for index, (sec_title, fields) in enumerate(_TRANSF_RESULT_SECTIONS):
            grid_row, grid_col = divmod(index, 2)
            frame = ttk.LabelFrame(results, text=sec_title, padding=8)
            frame.grid(
                row=grid_row,
                column=grid_col,
                sticky="nsew",
                padx=(0 if grid_col == 0 else 8, 0),
                pady=(0, 8),
            )

            for row, (key, label, unit) in enumerate(fields):
                ttk.Label(frame, text=label).grid(
                    row=row, column=0, sticky="w", padx=(0, 16), pady=1
                )
                var = tk.StringVar(value="")
                ttk.Label(frame, textvariable=var, font=("", 11, "bold")).grid(
                    row=row, column=1, sticky="w", pady=1
                )
                self._t_out_vars[key] = var

        ttk.Button(results, text="Close", command=self.destroy).grid(
            row=2, column=0, columnspan=2, sticky="e", pady=(4, 0)
        )

        # ---- reference tables (below the calculations) ----
        tables = ttk.Notebook(tab)
        tables.pack(fill="both", expand=True, pady=(12, 0))

        cores_frame = ttk.Frame(tables, padding=8)
        tables.add(cores_frame, text="Tabela 1 — Núcleos EE")
        self._core_tree = self._build_table(
            cores_frame,
            headers=(
                ("name", "Núcleo", "w"),
                ("ae", "Ae [cm²]", "e"),
                ("aw", "Aw [cm²]", "e"),
                ("aeaw", "Ae·Aw [cm⁴]", "e"),
            ),
            rows=[(f"{n}", f"{ae:g}", f"{aw:g}", f"{aeaw:g}")
                  for n, ae, aw, aeaw in transf.EE_CORES],
            iids=[str(i) for i in range(len(transf.EE_CORES))],
        )

        wires_frame = ttk.Frame(tables, padding=8)
        tables.add(wires_frame, text="Tabela 2 — Fios AWG")
        self._wire_tree = self._build_table(
            wires_frame,
            headers=(
                ("awg", "AWG", "e"),
                ("dcu", "Diâm. cobre [cm]", "e"),
                ("acu", "Área cobre [cm²]", "e"),
                ("diso", "Diâm. isol. [cm]", "e"),
                ("aiso", "Área isol. [cm²]", "e"),
                ("imax", "Imax [A]", "e"),
            ),
            rows=[(str(a), f"{dcu:g}", f"{acu:g}", f"{diso:g}", f"{aiso:g}", f"{imax:g}")
                  for a, dcu, acu, diso, aiso, imax in transf.AWG_WIRES],
            iids=[str(i) for i in range(len(transf.AWG_WIRES))],
        )

        self._selection_var = tk.StringVar(value="Selecione Calculate para escolher.")
        ttk.Label(
            tab, textvariable=self._selection_var, foreground="#0a7d2f"
        ).pack(fill="x", pady=(6, 0))

    # ---------------------------------------------------------------- tab 3

    def _build_assembly_tab(self, notebook) -> None:
        """Winding/assembly guide fed by the transformer design (tab 2)."""
        tab = ttk.Frame(notebook, padding=12)
        notebook.add(tab, text="Montagem HF")

        # ---- results grid ----
        results = ttk.Frame(tab)
        results.pack(fill="both", expand=True)
        for col in range(2):
            results.columnconfigure(col, weight=1)

        for index, (sec_title, fields) in enumerate(_ASSEMBLY_SECTIONS):
            grid_row, grid_col = divmod(index, 2)
            frame = ttk.LabelFrame(results, text=sec_title, padding=8)
            frame.grid(
                row=grid_row,
                column=grid_col,
                sticky="nsew",
                padx=(0 if grid_col == 0 else 8, 0),
                pady=(0, 8),
            )

            for row, (key, label, unit) in enumerate(fields):
                ttk.Label(frame, text=label).grid(
                    row=row, column=0, sticky="w", padx=(0, 16), pady=1
                )
                var = tk.StringVar(value="")
                ttk.Label(frame, textvariable=var, font=("", 11, "bold")).grid(
                    row=row, column=1, sticky="w", pady=1
                )
                self._a_out_vars[key] = var

        # ---- step-by-step winding instructions ----
        guide_frame = ttk.LabelFrame(tab, text="Passo a passo da bobinagem", padding=8)
        guide_frame.pack(fill="both", expand=True, pady=(4, 0))

        self._guide_text = tk.Text(
            guide_frame,
            width=78,
            height=9,
            wrap="word",
            relief="flat",
            background=self.cget("background"),
            font=("", 10),
            state="disabled",
            cursor="arrow",
        )
        self._guide_text.tag_configure("step", lmargin1=18, lmargin2=18, spacing3=3)
        self._guide_text.tag_configure("warn", foreground="#a33", lmargin1=18, lmargin2=18)
        self._guide_text.tag_configure("ok", foreground="#0a7d2f", lmargin1=18, lmargin2=18)
        self._guide_text.pack(fill="both", expand=True)

        footer = ttk.Frame(tab)
        footer.pack(fill="x", pady=(8, 0))
        ttk.Label(
            footer,
            text=(
                "Os condutores são dimensionados com o fio selecionado na "
                "Tabela 2 (limite de skin);\n"
                "a densidade de corrente é conferida contra o Imax do fio."
            ),
            foreground="#777",
            justify="left",
        ).pack(side="left")
        ttk.Button(footer, text="Close", command=self.destroy).pack(side="right")

    def _build_table(self, parent, headers, rows, iids):
        """Create a scrollable Treeview table and return it."""
        cols = [c[0] for c in headers]
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=10)
        for col_id, title, anchor in headers:
            tree.heading(col_id, text=title)
            tree.column(col_id, anchor=anchor, width=140 if col_id in ("name", "awg") else 110)

        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.tag_configure("selected", background="#cde8cd", font=("", 10, "bold"))

        for iid, values in zip(iids, rows):
            tree.insert("", "end", iid=iid, values=values)

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        return tree

    def _calculate(self) -> None:
        """Recompute converter (tab 1), transformer (tab 2), assembly (tab 3)."""
        if not self._calculate_converter():
            return
        if not self._calculate_transformer():
            return
        self._calculate_assembly()
        self._calculate_control()
        self._snubber.refresh(
            self._conv_result,
            float(self._in_vars["vin"].get()),
            float(self._in_vars["vout"].get()),
            float(self._in_vars["vin_max"].get()),
            float(self._in_vars["freq"].get()) * 1000,
        )

    def _toggle_inductor_mode(self) -> None:
        """Switch between designing L1/L2 and using the informed inductors."""
        fixed = self._use_inductors.get()
        state = "normal" if fixed else "readonly"
        for entry in self._l_entries.values():
            entry.configure(state=state)
        self._in_entries["duty"].configure(state="disabled" if fixed else "normal")
        self._calculate()

    def _calculate_converter(self) -> bool:
        try:
            vin = float(self._in_vars["vin"].get())
            vin_max = float(self._in_vars["vin_max"].get())
            vout = float(self._in_vars["vout"].get())
            iout = float(self._in_vars["iout"].get())
            ripple = float(self._in_vars["ripple"].get()) / 100
            eta = float(self._in_vars["eta"].get()) / 100
            duty = float(self._in_vars["duty"].get()) / 100
            freq = float(self._in_vars["freq"].get()) * 1000
        except ValueError:
            messagebox.showerror(
                "Entrada inválida", "Todos os campos devem ser numéricos."
            )
            return False

        fixed = self._use_inductors.get()
        if fixed:
            try:
                l1 = float(self._l_vars["l1"].get().replace(",", ".")) * 1e-6
                l2 = float(self._l_vars["l2"].get().replace(",", ".")) * 1e-6
            except ValueError:
                messagebox.showerror(
                    "Entrada inválida", "L1 e L2 devem ser numéricos (em µH)."
                )
                return False
            try:
                result = from_inductors(
                    vin=vin,
                    vin_max=vin_max,
                    vout=vout,
                    iout=iout,
                    ripple=ripple,
                    eta=eta,
                    freq=freq,
                    l1=l1,
                    l2=l2,
                )
            except ValueError as exc:
                messagebox.showerror("Indutores L1/L2", str(exc))
                return False
        else:
            try:
                result = calculate(
                    vin=vin,
                    vin_max=vin_max,
                    vout=vout,
                    iout=iout,
                    ripple=ripple,
                    eta=eta,
                    duty=duty,
                    freq=freq,
                )
            except ValueError as exc:
                messagebox.showerror("Invalid input", str(exc))
                return False
            self._l_vars["l1"].set(f"{result['L1'] * 1e6:.9g}")
            self._l_vars["l2"].set(f"{result['L2'] * 1e6:.9g}")

        if fixed:
            note = (
                f"Indutores fixos: n = {result['n']:.3f}, D = {result['D'] * 100:.2f} %, "
                f"D2 = {result['D2'] * 100:.2f} %, D3 = {result['D3'] * 100:.2f} %."
            )
            if result["D3"] <= 0.005:
                note += " D3 muito baixo: no limite DCM/CCM."
            self._conv_note_var.set(note)
        else:
            self._conv_note_var.set("")

        self._conv_result = result
        for _sec_title, _btn_label, _search_key, fields in _RESULT_SECTIONS:
            for key, _label, unit in fields:
                self._out_vars[key].set(_fmt(result[key], unit))
        return True

    def _calculate_transformer(self) -> bool:
        if self._conv_result is None:
            return False

        try:
            kw = float(self._t_in_vars["kw"].get())
            kp = float(self._t_in_vars["kp"].get())
            jmax = float(self._t_in_vars["jmax"].get())
            del_b = float(self._t_in_vars["del_b"].get())
            ae = float(self._t_in_vars["ae"].get())
            aw = float(self._t_in_vars["aw"].get())
            ae_aw_use = float(self._t_in_vars["ae_aw_use"].get())
            aco_iso = float(self._t_in_vars["aco_iso"].get())
            vin = float(self._in_vars["vin"].get())
            freq = float(self._in_vars["freq"].get()) * 1000
        except ValueError:
            messagebox.showerror(
                "Invalid input", "Todos os campos do transformador devem ser numéricos."
            )
            return False

        conv = self._conv_result
        try:
            t_result = transf_design(
                duty=conv["D"],
                vin=vin,
                il1_rms=conv["IL1_rms"],
                il1_max=conv["IL1_max"],
                il2_rms=conv["IL2_rms"],
                pin=conv["Pin"],
                freq=freq,
                n=conv["n"],
                kw=kw,
                kp=kp,
                jmax=jmax,
                del_b=del_b,
                ae=ae,
                aw=aw,
                ae_aw_use=ae_aw_use,
                aco_iso=aco_iso,
            )
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))
            return False

        for _sec_title, fields in _TRANSF_RESULT_SECTIONS:
            for key, _label, unit in fields:
                self._t_out_vars[key].set(_fmt_tf(t_result[key], unit))

        self._t_result = t_result
        self._update_tables(t_result, freq)
        return True

    # ------------------------------------------------------------- assembly

    def _calculate_assembly(self) -> None:
        """Fill the Montagem HF tab from the transformer design (tab 2)."""
        if self._t_result is None:
            return

        try:
            guide = transf.winding_guide(self._t_result)
        except ValueError as exc:
            for _sec_title, fields in _ASSEMBLY_SECTIONS:
                for key, _label, _unit in fields:
                    self._a_out_vars[key].set("—")
            self._set_guide([("warn", str(exc))])
            self._guide = None
            return

        self._guide = guide
        for _sec_title, fields in _ASSEMBLY_SECTIONS:
            for key, _label, unit in fields:
                self._a_out_vars[key].set(_fmt_tf(guide[key], unit))
        self._set_guide(self._guide_lines(guide))

    def _guide_lines(self, g: dict) -> list[tuple[str, str]]:
        """Build the step-by-step winding instructions (tag, text) pairs."""
        awg = g["wire_awg"]
        n1, n2 = g["N1"], g["N2"]
        c1, c2 = g["N1cond"], g["N2cond"]
        lines: list[tuple[str, str]] = [
            (
                "step",
                f"1. Preparar o primário: bobinar {n1} espiras com "
                f"{c1} fio(s) {awg} AWG em paralelo (torsionados).",
            ),
            (
                "step",
                f"   Área mínima exigida: {g['Awire1']:.4g} cm² → "
                f"{c1} × {g['wire_area_iso']:.4g} cm² = {c1 * g['wire_area_iso']:.4g} cm².",
            ),
            (
                "step",
                f"2. Preparar o secundário: bobinar {n2} espiras com "
                f"{c2} fio(s) {awg} AWG em paralelo (torsionados).",
            ),
            (
                "step",
                f"   Área mínima exigida: {g['Awire2']:.4g} cm² → "
                f"{c2} × {g['wire_area_iso']:.4g} cm² = {c2 * g['wire_area_iso']:.4g} cm².",
            ),
            (
                "step",
                f"3. Entreferro: {g['entreferro']:.4g} mm no total, "
                f"{g['entferr_side']:.4g} mm em cada lateral do núcleo.",
            ),
            (
                "step",
                f"4. Janela: ocupa {g['Aw_min']:.4g} cm² de {g['Aw']:g} cm² "
                f"(Exec = {g['Exec']:.3f}).",
            ),
        ]

        if c1 != g["N1cond_area"] or c2 != g["N2cond_area"]:
            lines.append(
                (
                    "warn",
                    "⚠ Os condutores acima da contagem por área devem-se ao Imax do "
                    f"fio {awg} AWG ({g['wire_imax']:g} A por condutor).",
                )
            )
        lines.append(
            (
                "ok" if g["cond_ok"] else "warn",
                f"{'✓' if g['cond_ok'] else '⚠'} Densidade de corrente: "
                f"{g['i1_cond']:.3f} A (prim.) e {g['i2_cond']:.3f} A (sec.) por condutor, "
                f"Imax = {g['wire_imax']:g} A.",
            )
        )
        lines.append(
            (
                "ok" if g["window_ok"] else "warn",
                f"{'✓' if g['window_ok'] else '⚠'} "
                + (
                    "O transformador cabe na janela do núcleo."
                    if g["window_ok"]
                    else "A janela do núcleo NÃO comporta os enrolamentos — use outro núcleo."
                ),
            )
        )
        return lines

    def _set_guide(self, lines: list[tuple[str, str]]) -> None:
        """Replace the step-by-step text widget contents."""
        self._guide_text.configure(state="normal")
        self._guide_text.delete("1.0", "end")
        for tag, text in lines:
            self._guide_text.insert("end", text + "\n", tag)
        self._guide_text.configure(state="disabled")

    # ---------------------------------------------------------------- tab 4

    def _build_control_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=12)
        notebook.add(tab, text="Malha de controle")

        inputs = ttk.LabelFrame(tab, text="Parâmetros da malha", padding=10)
        inputs.pack(side="left", fill="y", padx=(0, 12))

        for i, (key, label, unit, default) in enumerate(_CONTROL_INPUT_FIELDS):
            ttk.Label(inputs, text=label).grid(row=i, column=0, sticky="w", padx=(0, 8), pady=3)
            var = tk.StringVar(value=default)
            ttk.Entry(inputs, textvariable=var, width=10).grid(row=i, column=1, sticky="w", pady=3)
            ttk.Label(inputs, text=unit).grid(row=i, column=2, sticky="w", padx=(4, 0), pady=3)
            self._c_in_vars[key] = var

        row = len(_CONTROL_INPUT_FIELDS)
        ttk.Label(inputs, text="Tipo de compensadora").grid(
            row=row, column=0, sticky="w", padx=(0, 8), pady=3
        )
        ttk.Combobox(
            inputs, textvariable=self._c_type_var, values=_CONTROL_TYPE_CHOICES,
            state="readonly", width=12,
        ).grid(row=row, column=1, columnspan=2, sticky="w", pady=3)
        self._c_type_var.trace_add("write", lambda *_args: self._calculate_control())

        ttk.Button(inputs, text="Calculate", command=self._calculate_control).grid(
            row=row + 1, column=0, columnspan=3, sticky="ew", pady=(8, 0)
        )
        ttk.Label(
            inputs,
            text="Planta em corrente de pico (DCM), com Pin, L1, fs,\n"
                 "Vout, RL e C vindos da aba Flyback DCM.",
            foreground="#777", justify="left",
        ).grid(row=row + 2, column=0, columnspan=3, sticky="w", pady=(8, 0))

        results = ttk.Frame(tab)
        results.pack(side="left", fill="both", expand=True)

        plant_frame = ttk.LabelFrame(results, text="Planta (conversor)", padding=8)
        plant_frame.pack(fill="x")
        for row_index, (key, label) in enumerate((
            ("ipk", "Corrente de pico (Ipk)"),
            ("dc", "Ganho DC do laço (Gp·H)"),
            ("fp", "Polo da carga (fp)"),
            ("fesr", "Zero do ESR"),
        )):
            ttk.Label(plant_frame, text=label).grid(
                row=row_index, column=0, sticky="w", padx=(0, 16), pady=1
            )
            var = tk.StringVar(value="")
            ttk.Label(plant_frame, textvariable=var, font=("", 11, "bold")).grid(
                row=row_index, column=1, sticky="w", pady=1
            )
            self._c_out_vars[key] = var

        loop_frame = ttk.LabelFrame(results, text="Compensadoras possíveis", padding=8)
        loop_frame.pack(fill="x", pady=(8, 0))
        columns = ("type", "zeros", "poles", "pm", "ok")
        self._c_tree = ttk.Treeview(loop_frame, columns=columns, show="headings", height=3)
        for col, (heading, width) in zip(
            columns,
            (("Tipo", 170), ("Zeros (Hz)", 140), ("Polos (Hz)", 140),
             ("Margem (°)", 90), ("Atinge alvo", 100)),
        ):
            self._c_tree.heading(col, text=heading)
            self._c_tree.column(col, width=width, anchor="w")
        self._c_tree.pack(fill="x")

        detail_frame = ttk.LabelFrame(results, text="Tipo selecionado", padding=8)
        detail_frame.pack(fill="x", pady=(8, 0))
        ttk.Label(detail_frame, textvariable=self._c_detail_var, justify="left").pack(anchor="w")

        schematic_frame = ttk.LabelFrame(results, text="Esquemático do compensador", padding=8)
        schematic_frame.pack(fill="x", pady=(8, 0))
        self._c_canvas = tk.Canvas(
            schematic_frame, width=SCHEMATIC_WIDTH, height=SCHEMATIC_HEIGHT,
            background="white", highlightthickness=0,
        )
        self._c_canvas.pack(anchor="w")

        ttk.Label(results, textvariable=self._c_reason_var, foreground="#555",
                  wraplength=640, justify="left").pack(anchor="w", pady=(8, 0))
        ttk.Label(results, textvariable=self._c_warn_var, foreground="#b60",
                  wraplength=640, justify="left").pack(anchor="w", pady=(4, 0))
        ttk.Label(results, textvariable=self._c_error_var, foreground="#c00",
                  wraplength=640, justify="left").pack(anchor="w", pady=(4, 0))

    def _calculate_control(self) -> None:
        """Recompute the loop design (tab 4) from the converter results (tab 1)."""
        self._c_error_var.set("")
        self._c_warn_var.set("")
        if self._conv_result is None:
            return

        try:
            values = {key: float(self._c_in_vars[key].get()) for key, *_rest in _CONTROL_INPUT_FIELDS}
            vout = float(self._in_vars["vout"].get())
            fsw = float(self._in_vars["freq"].get()) * 1000
        except ValueError:
            self._c_error_var.set("Todos os campos da malha devem ser numéricos.")
            return

        conv = self._conv_result
        fc = values["fc"] * 1000
        try:
            plant = loop.plant_from_converter(
                vout=vout, rl=conv["RL"], c=conv["C"], pin=conv["Pin"], l1=conv["L1"],
                freq=fsw, ri=values["ri"], esr=values["esr"] / 1000, vref=values["vref"],
            )
            designs = loop.compare(plant, fc, values["pm"], values["rin"] * 1000)
        except ValueError as exc:
            self._c_error_var.set(str(exc))
            return

        recommended = loop.recommend(designs)
        choice = self._c_type_var.get()
        if choice == _CONTROL_TYPE_CHOICES[0]:
            selected = recommended
        else:
            selected = designs[_CONTROL_TYPE_CHOICES.index(choice) - 1]

        self._c_out_vars["ipk"].set(_fmt_si(plant.ipk, "A"))
        self._c_out_vars["dc"].set(f"{20 * math.log10(plant.gain * plant.divider):.1f} dB")
        self._c_out_vars["fp"].set(f"{plant.load_pole_hz:.4g} Hz")
        esr_zero = plant.esr_zero_hz
        self._c_out_vars["fesr"].set("—" if esr_zero is None else f"{esr_zero:.4g} Hz")

        self._c_tree.delete(*self._c_tree.get_children())
        for design in designs:
            name = design.label + (" (recomendado)" if design is recommended else "")
            zeros = ", ".join(f"{z:.4g}" for z in design.compensator.zeros_hz) or "—"
            poles = ", ".join(f"{p:.4g}" for p in design.compensator.poles_hz) or "—"
            self._c_tree.insert(
                "", "end",
                values=(name, zeros, poles, f"{design.pm_deg:.1f}",
                        "sim ✓" if design.feasible else "não ✗"),
            )

        lines = [
            f"{selected.label}: margem obtida {selected.pm_deg:.1f}° "
            f"(alvo {values['pm']:.0f}°)",
        ]
        parts = _schematic_values(selected.components, values["rin"] * 1000)
        draw_compensator(self._c_canvas, selected.stages, parts)
        self._c_detail_var.set("\n".join(lines))
        self._c_reason_var.set(loop.reason(plant, fc, selected))
        self._c_warn_var.set(
            "\n".join("⚠ " + note for note in loop.warnings(plant, fc, fsw, selected))
        )

    # ------------------------------------------------------------- selection

    def _update_tables(self, t_result: dict, freq: float) -> None:
        """Highlight the recommended core (Tabela 1) and wire (Tabela 2)."""
        core = transf.select_core(t_result["AeAw"])
        wire = transf.select_wire(t_result["Dia_max"])

        self._highlight(self._core_tree, None if core is None else transf.EE_CORES.index(core))
        self._highlight(self._wire_tree, None if wire is None else transf.AWG_WIRES.index(wire))

        parts = []
        if core is None:
            parts.append("Nenhum núcleo da Tabela 1 cobre o Ae·Aw necessário")
        else:
            parts.append(
                f"Núcleo selecionado: {core[0]} "
                f"(Ae·Aw = {core[3]:g} ≥ {t_result['AeAw']:.4g} cm⁴)"
            )
        if wire is None:
            parts.append("nenhum fio da Tabela 2 cabe no limite de skin")
        else:
            parts.append(
                f"Fio selecionado: {wire[0]} AWG "
                f"(diâm. isol. = {wire[3]:g} cm ≤ {t_result['Dia_max']:.4g} cm)"
            )
        self._selection_var.set("   ·   ".join(parts))

    @staticmethod
    def _highlight(tree: ttk.Treeview, index: int | None) -> None:
        """Select (and scroll to) row ``index``; clear the selection if ``None``."""
        for iid in tree.get_children():
            tree.item(iid, tags=())
        tree.selection_remove(tree.get_children())
        if index is None:
            return
        iid = str(index)
        tree.selection_set(iid)
        tree.item(iid, tags=("selected",))
        tree.see(iid)




def launch(master, db, search_inventory: Callable[[str], None] | None = None, open_part: Callable[[int], None] | None = None) -> None:
    """Open the flyback calculator dialog.

    ``db`` and ``open_part`` are accepted for a uniform tool signature but are
    unused by this tool (the "Find in inventory" actions are delegated to
    ``search_inventory``).
    """
    FlybackToolDialog(master, search_inventory=search_inventory)
