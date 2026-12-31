"""Pre-sizing calculators (CALC_DC_DC and CALC_INVERSOR), with the spreadsheet's formulas."""

from __future__ import annotations

import math
from typing import Any

DC_TOPOLOGIES = ("Buck", "Boost", "Buck-Boost inversor", "SEPIC", "Flyback", "Forward")
INVERTER_TOPOLOGIES = ("Ponte completa", "Meia ponte")

DC_NOTE = "Use como ponto de partida; confirmar modo CCM/DCM, modelo do controlador e datasheets."
DC_ALERT_IN_SCOPE = (
    "Pré-dimensionamento parcial - validar perdas, esforços, térmica, EMI e controle"
)
DC_ALERT_OUT_OF_SCOPE = "Topologia fora do escopo automático"

INVERTER_OK = "Barramento nominal atende ao cálculo ideal; validar em pior caso"
INVERTER_LOW_MARGIN = "MARGEM BAIXA - verificar ripple e afundamentos"
INVERTER_INSUFFICIENT = "BARRAMENTO INSUFICIENTE"


def _div(numerator: float, denominator: float) -> float:
    return 0.0 if denominator == 0 else numerator / denominator


def dc_dc(v: dict[str, Any]) -> dict[str, Any]:
    topo = v["topologia"]
    vin_min, vin_max, vin = v["vin_min"], v["vin_max"], v["vin_nom"]
    vout, iout, eff, fsw = v["vout"], v["iout"], v["eficiencia"], v["fsw"]
    ripple_i, ripple_v = v["ripple_corrente"], v["ripple_tensao"]
    ratio, margin = v["np_ns"], v["margem_vds"]

    p_out = vout * iout
    p_in = _div(p_out, eff)
    losses = p_in - p_out
    current_min = _div(p_in, vin_min)

    if topo == "Buck":
        duty = _div(vout, vin)
    elif topo == "Boost":
        duty = 1 - _div(vin, vout)
    elif topo in ("Buck-Boost inversor", "SEPIC"):
        duty = _div(vout, vin + vout)
    elif topo == "Flyback":
        duty = _div(vout * ratio, vin + vout * ratio)
    else:
        duty = 0.0

    if topo == "Buck":
        stress = vin_max * (1 + margin)
    elif topo in ("Boost", "Buck-Boost inversor", "SEPIC"):
        stress = (vin_max + vout) * (1 + margin)
    elif topo == "Flyback":
        stress = (vin_max + vout * ratio) * (1 + margin)
    else:
        stress = 0.0

    ripple_target = iout * ripple_i if topo == "Buck" else current_min * ripple_i

    inductance = 0.0
    if topo in ("Buck", "Boost", "Buck-Boost inversor", "SEPIC"):
        if duty > 0 and ripple_target > 0 and fsw > 0:
            if topo == "Buck":
                inductance = 1000 * (vin - vout) * duty / (ripple_target * fsw)
            else:
                inductance = 1000 * vin * duty / (ripple_target * fsw)

    capacitance = 0.0
    if topo == "Buck":
        capacitance = _div(125 * ripple_target, fsw * vout * ripple_v)

    in_scope = topo in ("Buck", "Boost", "Buck-Boost inversor", "SEPIC", "Flyback")
    return {
        "potencia_saida": p_out,
        "potencia_entrada": p_in,
        "perdas": losses,
        "corrente_entrada_min": current_min,
        "duty": duty,
        "esforco_vds": stress,
        "ripple_corrente_alvo": ripple_target,
        "indutancia_uh": inductance,
        "capacitancia_uf": capacitance,
        "observacao": DC_NOTE,
        "alerta": DC_ALERT_IN_SCOPE if in_scope else DC_ALERT_OUT_OF_SCOPE,
    }


def inverter(v: dict[str, Any]) -> dict[str, Any]:
    topo = v["topologia"]
    bus, vac, va = v["barramento"], v["tensao_ac"], v["va"]
    pf, eff, mod = v["fator_potencia"], v["eficiencia"], v["modulacao"]
    f_pwm, f_out = v["fpwm"], v["fout"]
    inductor, capacitor = v["indutor"], v["capacitor"]

    p_active = va * pf
    i_rms = _div(va, vac)

    if topo == "Ponte completa":
        vdc_min = _div(vac * math.sqrt(2), mod)
    elif topo == "Meia ponte":
        vdc_min = _div(2 * vac * math.sqrt(2), mod)
    else:
        vdc_min = 0.0

    i_bus = _div(p_active, bus * eff)
    losses = _div(p_active, eff) - p_active if eff != 0 else 0.0

    resonance = 0.0
    if inductor > 0 and capacitor > 0:
        resonance = 15915.494 / math.sqrt(inductor * capacitor)

    ratio = _div(f_pwm * 1000, f_out)
    margin = _div(bus - vdc_min, vdc_min)

    if bus < vdc_min:
        check = INVERTER_INSUFFICIENT
    elif margin < 0.1:
        check = INVERTER_LOW_MARGIN
    else:
        check = INVERTER_OK

    return {
        "potencia_ativa": p_active,
        "corrente_saida": i_rms,
        "vdc_min": vdc_min,
        "corrente_barramento": i_bus,
        "perdas": losses,
        "ressonancia_hz": resonance,
        "relacao_fsw_fout": ratio,
        "margem_barramento": margin,
        "checagem": check,
    }
