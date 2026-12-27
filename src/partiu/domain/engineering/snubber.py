"""RCD clamp (snubber) design for the flyback converter (pure math, no GUI).

The clamp absorbs the energy stored in the primary leakage inductance at each
switch-off. The clamp resistor dissipates it, and the clamp capacitor holds the
clamp voltage almost constant over the switching cycle.

Standard equations (Erickson & Maksimović, ch. 2.6):

    Vr      = n * Vout                          reflected voltage
    E_lk    = 1/2 * Llk * Ipk^2                  energy per cycle
    P_R     = E_lk * f * Vcl / (Vcl - Vr)        power in the clamp resistor
    R       = Vcl^2 / P_R
    C       = E_lk / (Vcl * dV)                  clamp capacitor for ripple dV

Inputs: ``llk`` in H, ``ipk`` in A, ``freq`` in Hz, ``ripple`` as a fraction of Vcl.
"""

from __future__ import annotations

from typing import Any


def rcd_clamp(
    ipk: float,
    llk: float,
    n: float,
    vout: float,
    vin_max: float,
    vcl_ratio: float,
    freq: float,
    ripple: float,
) -> dict[str, Any]:
    if ipk <= 0 or llk <= 0 or n <= 0 or vout <= 0 or vin_max <= 0 or freq <= 0:
        raise ValueError("corrente, indutância, relação, tensões e frequência devem ser > 0")
    if vcl_ratio <= 1:
        raise ValueError("Vcl/Vr deve ser maior que 1 (a tensão de grampo precisa superar Vr)")
    if not 0 < ripple < 1:
        raise ValueError("ondulação do grampo deve estar entre 0 e 100 %")

    vr = n * vout
    vcl = vcl_ratio * vr
    e_lk = 0.5 * llk * ipk**2
    p_r = e_lk * freq * vcl / (vcl - vr)
    r = vcl**2 / p_r
    dv = ripple * vcl
    c = e_lk / (vcl * dv)

    return {
        "Vr": vr,
        "Vcl": vcl,
        "E_lk": e_lk,
        "P_R": p_r,
        "R": r,
        "C": c,
        "dV": dv,
        "Vds_pico": vin_max + vcl,
        "V_diodo": vcl,
    }
