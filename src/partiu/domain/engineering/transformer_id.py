"""Transformer identification from measured winding inductances (pure math, no GUI).

Two windings on the same core satisfy ``L ∝ N²``, so the turns ratio follows
from the measured self-inductances alone::

    N_i / N_p = sqrt(L_i / L_p)

This assumes coupling ``k ≈ 1`` (windings sharing the core). Leakage makes the
real ratio differ slightly, so the result is an estimate.

With the input voltage applied to the primary (no load), each winding shows
``V_i = Vin · N_i / N_p``. Current capacity needs the wire gauge (AWG, Tabela 2
of :mod:`partiu.domain.engineering.transformer`); it is optional and, when
given, limits the power through the primary and the secondaries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .transformer import AWG_WIRES

#: Primary inductance at or above which the core is taken as laminated iron
#: (mains-frequency transformer) [H].
AC_MIN_L = 0.1

#: Primary inductance at or below which the core is taken as ferrite with gap
#: (switching transformer / flyback) [H].
HF_MAX_L = 10e-3


@dataclass(frozen=True)
class Winding:
    """One measured winding: name, self-inductance [H] and optional AWG gauge."""

    name: str
    inductance: float
    awg: int | None = None


@dataclass(frozen=True)
class WindingResult:
    """Derived values for one winding.

    * ``turns_ratio`` — ``N_i / N_p`` (1.0 for the primary)
    * ``voltage``     — ideal voltage on the winding for ``Vin`` on the primary [V]
    * ``imax``        — max RMS current from the wire gauge [A], ``None`` without AWG
    * ``power``       — ``voltage · imax`` [VA], ``None`` without AWG
    """

    name: str
    is_primary: bool
    inductance: float
    turns_ratio: float
    voltage: float
    imax: float | None
    power: float | None


@dataclass(frozen=True)
class IdentificationResult:
    """Full identification: suggested type, per-winding values and power limit.

    * ``kind``            — ``"flyback / HF"``, ``"rede (AC)"`` or ``"indefinido"``
    * ``kind_reason``     — explanation of the suggestion
    * ``max_power``       — estimated max power [VA], ``None`` when AWG is missing
    * ``primary_current`` — primary RMS current at ``max_power`` [A]
    """

    kind: str
    kind_reason: str
    windings: list[WindingResult]
    max_power: float | None
    primary_current: float | None


def turns_ratio(l_primary: float, l_winding: float) -> float:
    """Turns ratio ``N_winding / N_primary`` from the two self-inductances."""
    if l_primary <= 0 or l_winding <= 0:
        raise ValueError("inductances must be > 0")
    return math.sqrt(l_winding / l_primary)


def ratio_label(n: float) -> str:
    """Primary:secondary ratio string (``Np : Ns``) for a turns ratio ``n = Ns/Np``."""
    if n <= 0:
        raise ValueError("turns ratio must be > 0")
    if n <= 1:
        return f"{1 / n:.3g} : 1"
    return f"1 : {n:.3g}"


def wire_imax(awg: int) -> float:
    """Max RMS current [A] of an AWG wire from Tabela 2."""
    for wire in AWG_WIRES:
        if wire[0] == awg:
            return wire[5]
    raise ValueError(f"AWG {awg} is not in Tabela 2")


def classify(primary_inductance: float) -> tuple[str, str]:
    """Suggest the transformer type from the primary inductance [H]."""
    if primary_inductance >= AC_MIN_L:
        return (
            "rede (AC)",
            f"indutância do primário ≥ {AC_MIN_L * 1e3:.0f} mH: "
            "núcleo laminado de ferro, típico de trafo de rede",
        )
    if primary_inductance <= HF_MAX_L:
        return (
            "flyback / HF",
            f"indutância do primário ≤ {HF_MAX_L * 1e3:.0f} mH: "
            "núcleo de ferrite com gap, típico de flyback/chaveado",
        )
    return (
        "indefinido",
        f"indutância do primário entre {HF_MAX_L * 1e3:.0f} mH e {AC_MIN_L * 1e3:.0f} mH: "
        "a indutância sozinha não basta; confira o núcleo",
    )


def identify(windings: list[Winding], primary: int, vin: float) -> IdentificationResult:
    """Identify a transformer from its measured windings.

    ``primary`` is the index of the winding that receives ``vin``.
    """
    if len(windings) < 2:
        raise ValueError("at least two windings are required")
    if not 0 <= primary < len(windings):
        raise ValueError("invalid primary winding")
    if vin <= 0:
        raise ValueError("Vin must be > 0")
    for winding in windings:
        if winding.inductance <= 0:
            raise ValueError(f"inductance of {winding.name} must be > 0")

    p = windings[primary]
    kind, reason = classify(p.inductance)

    results: list[WindingResult] = []
    secondary_power: float | None = 0.0
    for index, winding in enumerate(windings):
        n = turns_ratio(p.inductance, winding.inductance)
        voltage = vin * n
        imax = wire_imax(winding.awg) if winding.awg is not None else None
        power = voltage * imax if imax is not None else None
        results.append(
            WindingResult(
                name=winding.name,
                is_primary=index == primary,
                inductance=winding.inductance,
                turns_ratio=n,
                voltage=voltage,
                imax=imax,
                power=power,
            )
        )
        if index != primary:
            if power is None or secondary_power is None:
                secondary_power = None
            else:
                secondary_power += power

    primary_power = results[primary].power
    if primary_power is not None and secondary_power is not None:
        max_power = min(primary_power, secondary_power)
    else:
        max_power = None
    primary_current = max_power / vin if max_power is not None else None

    return IdentificationResult(
        kind=kind,
        kind_reason=reason,
        windings=results,
        max_power=max_power,
        primary_current=primary_current,
    )
