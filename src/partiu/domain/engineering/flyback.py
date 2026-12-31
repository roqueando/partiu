"""Flyback DCM converter design calculator (pure math, no GUI).

Equations of the flyback converter in discontinuous conduction mode (DCM), as
presented in Hart, *Eletrônica de Potência*. Notation:

* ``n = Np / Ns`` (primary to secondary turns ratio)
* ``D``  : primary on-time fraction (at Vin min, the maximum duty)
* ``D2`` : secondary (demagnetization) fraction, ``D2 = Vin·D / (n·Vout)``
* ``D3`` : idle fraction, ``D3 = 1 - D - D2``. Must be > 0 for DCM.

Power is taken from ``Pin = Pout / η``. The energy stored in the magnetizing
inductance Lm during each cycle is delivered to the output:

    Ipk1 = 2·Pin / (Vin·D)                 peak primary current
    Lm   = Vin·D / (Ipk1·fs) = (Vin·D)² / (2·Pin·fs)
    L1   = Lm                              primary self-inductance (magnetizing)
    L2   = Lm / n²                         secondary self-inductance (referred)
    Ipk2 = n·Ipk1                          peak secondary current

All outputs are returned in SI units (A, V, H, F, Ω, W). Inputs ``ripple``,
``eta`` and ``duty`` are fractions (0..1); ``freq`` is in Hz.
"""

from __future__ import annotations

import math
from typing import Any


def calculate(
    vin: float,
    vin_max: float,
    vout: float,
    iout: float,
    ripple: float,
    eta: float,
    duty: float,
    freq: float,
    idle_min: float = 0.10,
) -> dict[str, Any]:
    """Compute every flyback DCM design value for the given parameters.

    The turns ratio ``n = Np/Ns`` is fractional when the output is higher than
    the reflected input (e.g. 100 V out from 12 V in gives n ≈ 0.12). It is set
    so the idle time at Vin min is ``idle_min`` (fraction of the period).
    """
    if vin <= 0 or vin_max <= 0 or vout <= 0 or iout <= 0 or freq <= 0:
        raise ValueError("voltages, current and frequency must be > 0")
    if not 0 < eta <= 1:
        raise ValueError("eta must be in (0, 1]")
    if not 0 < duty < 1:
        raise ValueError("duty must be in (0, 1)")
    if ripple < 0:
        raise ValueError("ripple must be >= 0")
    if not 0 < idle_min < 1 - duty:
        raise ValueError("idle time must be > 0 and leave room for D + D2")

    rl = vout / iout                          # load resistance [Ω]
    pout = vout * iout                        # output power [W]
    pin = pout / eta                          # input power [W]

    # Volt-second balance Vin·D = n·Vout·D2 with D2 = 1 - D - idle_min.
    n = (vin * duty) / (vout * (1 - duty))
    new_duty = 1 / (((1/n)*(vin/vout))+1)
    d2 = vin * duty / (n * vout)              # secondary conduction fraction
    d3 = 1 - duty - d2                        # idle fraction (DCM)

    il1_max = 2 * pout / (vin * new_duty)          # peak primary current [A]
    il1_avg = il1_max * new_duty / 2              # avg primary current [A]
    il1_rms = il1_max * math.sqrt(new_duty / 3)   # RMS primary current [A]

    lm = (vin * new_duty) / (il1_max * freq)      # magnetizing inductance [H]
    l1 = lm                                   # primary self-inductance [H]
    l2 = lm / n ** 2                          # secondary self-inductance [H]

    il2_max = (2 * (vout **2) * n) / (vin * new_duty * rl)                     # peak secondary current [A]
    il2_avg = iout                            # avg secondary current [A]
    il2_rms = (2 * vout / rl)  * math.sqrt((vout * n)/(3*vin*new_duty))     # RMS secondary current [A]

    delta_vout = vout * ripple                # output voltage ripple [V]
    c = (iout * new_duty) / (delta_vout * freq)   # output capacitance [F]
    dt = 1-new_duty
    ic_rms = (vout/rl) * math.sqrt((((dt**2)-(4*dt)+4)/(3*dt))+new_duty)

    d_min = vin * new_duty / vin_max              # duty at Vin max (constant peak current)
    vds_max = vin + vout * n                  # max drain-source voltage @ Vin [V]
    vds_max_vinmax = vin_max + vout * n       # max drain-source voltage @ Vin_max [V]
    vd_max = -((vin_max / n) + vout)          # diode max reverse voltage [V]

    return {
        # converter
        "RL": rl,
        "Pout": pout,
        "Pin": pin,
        "n": n,
        "D": new_duty,
        "D2": d2,
        "D3": d3,
        "D_min": d_min,
        # primary / MOSFET
        "IL1_max": il1_max,
        "IL1_avg": il1_avg,
        "IL1_rms": il1_rms,
        "Lm": lm,
        "L1": l1,
        "IQ1_max": il1_max,
        "IQ1_avg": il1_avg,
        "IQ1_rms": il1_rms,
        "Vds_max": vds_max,
        "Vds_max_vinmax": vds_max_vinmax,
        # secondary / diode
        "IL2_max": il2_max,
        "IL2_avg": il2_avg,
        "IL2_rms": il2_rms,
        "L2": l2,
        "ID_max": il2_max,
        "ID_avg": il2_avg,
        "ID_rms": il2_rms,
        "VD_max": vd_max,
        # output capacitor
        "delta_Vout": delta_vout,
        "C": c,
        "IC_rms": ic_rms,
    }


def from_inductors(
    vin: float,
    vin_max: float,
    vout: float,
    iout: float,
    ripple: float,
    eta: float,
    freq: float,
    l1: float,
    l2: float,
) -> dict[str, Any]:
    """Recalculate the flyback DCM from fixed inductances ``l1`` and ``l2``.

    The turns ratio comes from the inductance ratio, ``n = sqrt(L1/L2)``. The
    peak current comes from the energy delivered each cycle with L1, and the
    duty is solved from ``Ipk = Vin·D/(L1·fs)`` instead of being an input.
    Raises ``ValueError`` when those inductors leave DCM at Vin min.
    """
    if vin <= 0 or vin_max <= 0 or vout <= 0 or iout <= 0 or freq <= 0:
        raise ValueError("voltages, current and frequency must be > 0")
    if not 0 < eta <= 1:
        raise ValueError("eta must be in (0, 1]")
    if ripple < 0:
        raise ValueError("ripple must be >= 0")
    if l1 <= 0 or l2 <= 0:
        raise ValueError("L1 e L2 devem ser > 0")

    rl = vout / iout                          # load resistance [Ω]
    pout = vout * iout                        # output power [W]
    pin = pout / eta                          # input power [W]

    n = math.sqrt(l1 / l2)                    # turns ratio from L1/L2
    il1_max = math.sqrt(2 * pout / (l1 * freq))  # peak primary current [A]
    new_duty = (il1_max * l1 * freq) / vin    # duty solved from L1
    if new_duty >= 1:
        raise ValueError(
            f"Com L1 = {l1 * 1e6:.4g} µH o duty calculado é {new_duty * 100:.1f} % "
            "(>= 100 %). Reduza L1, aumente a frequência ou a tensão de entrada."
        )
    d2 = vin * new_duty / (n * vout)          # secondary conduction fraction
    d3 = 1 - new_duty - d2                    # idle fraction (DCM)
    if d3 < -1e-6:
        raise ValueError(
            f"Fora de DCM em Vin min: D = {new_duty * 100:.1f} %, "
            f"D2 = {d2 * 100:.1f} %, D + D2 = {(new_duty + d2) * 100:.1f} % "
            "(> 100 %). Reduza L1/L2."
        )
    if d3 < 0:
        d3 = 0.0

    il1_avg = il1_max * new_duty / 2              # avg primary current [A]
    il1_rms = il1_max * math.sqrt(new_duty / 3)   # RMS primary current [A]

    lm = l1                                   # magnetizing inductance [H]
    l2_out = l2

    il2_max = n * il1_max                     # peak secondary current [A]
    il2_avg = iout                            # avg secondary current [A]
    il2_rms = il2_max * math.sqrt(d2 / 3)     # RMS secondary current [A]

    delta_vout = vout * ripple                # output voltage ripple [V]
    c = (iout * new_duty) / (delta_vout * freq)   # output capacitance [F]
    dt = 1 - new_duty
    ic_rms = (vout / rl) * math.sqrt((((dt**2) - (4 * dt) + 4) / (3 * dt)) + new_duty)

    d_min = vin * new_duty / vin_max              # duty at Vin max
    vds_max = vin + vout * n                  # max drain-source voltage @ Vin [V]
    vds_max_vinmax = vin_max + vout * n       # max drain-source voltage @ Vin_max [V]
    vd_max = -((vin_max / n) + vout)          # diode max reverse voltage [V]

    return {
        # converter
        "RL": rl,
        "Pout": pout,
        "Pin": pin,
        "n": n,
        "D": new_duty,
        "D2": d2,
        "D3": d3,
        "D_min": d_min,
        # primary / MOSFET
        "IL1_max": il1_max,
        "IL1_avg": il1_avg,
        "IL1_rms": il1_rms,
        "Lm": lm,
        "L1": l1,
        "IQ1_max": il1_max,
        "IQ1_avg": il1_avg,
        "IQ1_rms": il1_rms,
        "Vds_max": vds_max,
        "Vds_max_vinmax": vds_max_vinmax,
        # secondary / diode
        "IL2_max": il2_max,
        "IL2_avg": il2_avg,
        "IL2_rms": il2_rms,
        "L2": l2_out,
        "ID_max": il2_max,
        "ID_avg": il2_avg,
        "ID_rms": il2_rms,
        "VD_max": vd_max,
        # output capacitor
        "delta_Vout": delta_vout,
        "C": c,
        "IC_rms": ic_rms,
    }


#: Default input values (UI units: V / A / % / kHz) matching the reference design.
DEFAULTS: dict[str, float] = {
    "vin": 12.0,
    "vin_max": 35.0,
    "vout": 5.0,
    "iout": 2.5,
    "ripple": 0.5,   # %
    "eta": 70.0,     # %
    "duty": 45.0,    # %
    "freq": 65.0,    # kHz
}


def defaults() -> dict[str, float]:
    """Return a copy of the default input values."""
    return dict(DEFAULTS)
