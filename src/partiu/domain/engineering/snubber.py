"""RCD clamp (snubber) design for the flyback converter (pure math, no GUI).

The clamp absorbs the energy stored in the primary leakage inductance at each
switch-off. The clamp resistor dissipates it, and the clamp capacitor holds the
clamp voltage almost constant over the switching cycle.

Standard equations (Erickson & Maksimović, ch. 2.6):

    Vr      = n * Vout                          reflected voltage
    E_lk    = 1/2 * Llk * Ipk^2                  energy per cycle
    P_R     = E_lk * f * vsnu / (vsnu - Vr)        power in the clamp resistor
    R       = vsnu^2 / P_R
    C       = E_lk / (vsnu * dV)                  clamp capacitor for ripple dV

Inputs: ``llk`` in H, ``ipk`` in A, ``freq`` in Hz, ``ripple`` as a fraction of vsnu.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

@dataclass
class SnubberParams:
    vds_max: float
    frequency: float
    leak_inductance: float
    il1_max: float
    vin: float
    vout: float
    ripple_pct: float

@dataclass
class SnubberResults:
    vsnu: float
    psnu: float
    rsnu: float
    csnu: float

def calc_snubber(params: SnubberParams) -> SnubberResults:
    vsnu = 1.3 * params.vds_max
    psnu = (0.5 * params.frequency * params.leak_inductance * params.il1_max) / (1 - ((params.vin + (params.vout**2))/vsnu))
    rsnu = (vsnu**2)/psnu
    ripple_vsnu = params.ripple_pct * vsnu
    csnu = psnu/(params.frequency*vsnu*ripple_vsnu)

    return SnubberResults(
        vsnu=vsnu,
        psnu=psnu,
        rsnu=rsnu,
        csnu=csnu
    )

def rcd_clamp(
    ipk: float,
    llk: float,
    n: float,
    vout: float,
    vin_max: float,
    vsnu_ratio: float,
    freq: float,
    ripple: float,
    vds_max: float
) -> dict[str, Any]:
    if ipk <= 0 or llk <= 0 or n <= 0 or vout <= 0 or vin_max <= 0 or freq <= 0:
        raise ValueError("corrente, indutância, relação, tensões e frequência devem ser > 0")
    if vsnu_ratio <= 1:
        raise ValueError("vsnu/Vr deve ser maior que 1 (a tensão de grampo precisa superar Vr)")
    if not 0 < ripple < 1:
        raise ValueError("ondulação do grampo deve estar entre 0 e 100 %")

    vr = n * vout
    vsnu = 1.3 * vds_max
    e_lk = 0.5 * llk * ipk**2
    p_snu = (0.5 * freq * llk * ipk**2)/(1-((vin_max + (vout**n))/vsnu))
    r = vsnu**2 / p_snu
    dv = ripple * vsnu
    c = p_snu / (freq * vsnu * dv)

    return {
        "Vr": vr,
        "Vsnu": vsnu,
        "E_lk": e_lk,
        "P_R": p_snu,
        "R": r,
        "C": c,
        "dV": dv,
        "Vds_pico": vin_max + vsnu,
        "V_diodo": vsnu,
    }
