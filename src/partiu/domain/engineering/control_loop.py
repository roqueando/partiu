"""Feedback loop design for a DCM flyback (pure math, no GUI).

Model: peak-current-mode control in DCM (the mode of :mod:`.flyback`).

* Plant (control voltage → output voltage)::

      Gp(s) = (Vout / (Ipk · Ri)) · (1 + s·ESR·C) / (1 + s/ωp),   ωp = 2 / (RL·C)

  In DCM the energy delivered per cycle is ``½·L1·Ipk²·fs = Pin``, so
  ``Ipk = sqrt(2·Pin / (L1·fs))``. The load pole is ``2/(RL·C)`` because the
  average output current grows with ``Ipk²``, which doubles the RC time
  constant seen by the small-signal output. The DCM flyback has no right-half
  plane zero, so a lead compensator is enough in most cases.

* Feedback divider ``H = Vref / Vout`` closes the loop: ``T(s) = Ca(s)·Gp(s)·H``.

* Compensator (error amplifier)::

      Ca(s) = (K/s) · Π_i (1 + s/ωz_i) / (1 + s/ωp_i)

  ``Tipo I``   — integrator only (no lead stage)
  ``Tipo II``  — integrator + one lead stage
  ``Tipo III`` — integrator + two lead stages (split phase boost)

Frequencies are stored in Hz; ``K`` is in rad/s so that ``Ca`` is dimensionless.
The approximations (ideal DCM, no sampling delay, ESR at the sensed node) make
the result a starting point to be confirmed by simulation or a Bode measurement.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass

#: Largest phase lead a single lead stage is allowed to provide [deg].
MAX_STAGE_LEAD_DEG = 80.0

#: Phase margin tolerance when checking the target [deg].
PM_TOLERANCE_DEG = 1.0

#: Control voltage ``Ri·Ipk`` above which the warning is shown [V].
CONTROL_VOLTAGE_MAX = 2.5

#: Feedback capacitor below which the warning suggests a new Rin [F].
CF_MIN_PRACTICAL = 1e-9

#: Feedback capacitor the suggested Rin aims for [F].
CF_TARGET = 10e-9

#: Compensator type labels, indexed by the number of lead stages.
TYPE_LABELS = {0: "Tipo I", 1: "Tipo II", 2: "Tipo III"}


@dataclass(frozen=True)
class Plant:
    """Converter small-signal data needed for the loop.

    ``vout`` [V], ``ipk`` [A], ``ri`` current-sense gain [V/A], ``rl`` [Ω],
    ``c`` output capacitance [F], ``esr`` [Ω], ``vref`` reference [V].
    """

    vout: float
    ipk: float
    ri: float
    rl: float
    c: float
    esr: float
    vref: float

    def __post_init__(self) -> None:
        for name in ("vout", "ipk", "ri", "rl", "c", "vref"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be > 0")
        if self.esr < 0:
            raise ValueError("esr must be >= 0")

    @property
    def gain(self) -> float:
        """Plant DC gain ``Vout / (Ipk·Ri)`` [V/V of control voltage]."""
        return self.vout / (self.ipk * self.ri)

    @property
    def divider(self) -> float:
        """Feedback divider ``Vref / Vout``."""
        return self.vref / self.vout

    @property
    def load_pole_hz(self) -> float:
        """Load pole ``fp = ωp/2π = 1/(π·RL·C)`` [Hz]."""
        return 1.0 / (math.pi * self.rl * self.c)

    @property
    def esr_zero_hz(self) -> float | None:
        """ESR zero ``1/(2π·ESR·C)`` [Hz], ``None`` when ESR is zero."""
        if self.esr == 0:
            return None
        return 1.0 / (2 * math.pi * self.esr * self.c)

    def response(self, f_hz: float) -> complex:
        """Plant ``Gp(j2πf)`` (without the feedback divider)."""
        s = 1j * 2 * math.pi * f_hz
        numerator = 1 + s * self.esr * self.c
        denominator = 1 + 1j * f_hz / self.load_pole_hz
        return self.gain * numerator / denominator


@dataclass(frozen=True)
class Compensator:
    """``Ca(s) = (k/s)·Π(1+j f/fz)/(1+j f/fp)`` with frequencies in Hz."""

    k: float
    zeros_hz: tuple[float, ...]
    poles_hz: tuple[float, ...]

    def response(self, f_hz: float) -> complex:
        s = 1j * 2 * math.pi * f_hz
        value = self.k / s
        for fz, fp in zip(self.zeros_hz, self.poles_hz):
            value *= (1 + 1j * f_hz / fz) / (1 + 1j * f_hz / fp)
        return value


@dataclass(frozen=True)
class LoopDesign:
    """Compensator design for one type.

    * ``stages``      — number of lead stages (0, 1 or 2)
    * ``pm_deg``      — phase margin achieved at the crossover [deg]
    * ``feasible``    — target met with a single-stage lead within the limit
    * ``components``  — op-amp values: ``Cf``, ``Rf``, ``Cp`` (Tipo II/III) and
      ``Rg``, ``Cg`` (Tipo III input network). Rin is the input resistor.
    """

    stages: int
    label: str
    compensator: Compensator
    pm_deg: float
    feasible: bool
    components: dict[str, float]


def plant_from_converter(
    *,
    vout: float,
    rl: float,
    c: float,
    pin: float,
    l1: float,
    freq: float,
    ri: float,
    esr: float,
    vref: float,
) -> Plant:
    """Build the plant from the converter operating point (``freq`` in Hz)."""
    if pin <= 0 or l1 <= 0 or freq <= 0:
        raise ValueError("Pin, L1 and frequency must be > 0")
    ipk = math.sqrt(2 * pin / (l1 * freq))
    return Plant(vout=vout, ipk=ipk, ri=ri, rl=rl, c=c, esr=esr, vref=vref)


def _wrap_deg(angle_deg: float) -> float:
    return (angle_deg + 180.0) % 360.0 - 180.0


def loop_gain(plant: Plant, comp: Compensator, f_hz: float) -> complex:
    """Open loop ``T(j2πf) = Ca · Gp · H``."""
    return comp.response(f_hz) * plant.response(f_hz) * plant.divider


def design(plant: Plant, fc_hz: float, pm_target_deg: float, stages: int, rin: float) -> LoopDesign:
    """Design a compensator with ``stages`` lead stages crossing over at ``fc_hz``.

    The lead is split into ``stages`` identical pairs centred on ``fc``
    (geometric centre, the usual lead-network rule). The integrator gain ``K``
    makes ``|T(j2πfc)| = 1``. ``rin`` [Ω] is the input resistor of the op-amp
    realization used for the component values.
    """
    if stages not in TYPE_LABELS:
        raise ValueError("stages must be 0, 1 or 2")
    if fc_hz <= 0 or rin <= 0:
        raise ValueError("crossover and Rin must be > 0")
    if not 0 < pm_target_deg < 180:
        raise ValueError("phase margin target must be between 0 and 180°")

    plant_phase = math.degrees(cmath.phase(plant.response(fc_hz) * plant.divider))
    lead_total = 0.0 if stages == 0 else max(pm_target_deg - 90.0 - plant_phase, 0.0)
    per_stage = lead_total / stages if stages else 0.0
    applied = min(per_stage, MAX_STAGE_LEAD_DEG)

    phi = math.radians(applied)
    m = (1 + math.sin(phi)) / (1 - math.sin(phi))
    fz = fc_hz / math.sqrt(m)
    fpole = fc_hz * math.sqrt(m)
    zeros = tuple(fz for _ in range(stages))
    poles = tuple(fpole for _ in range(stages))

    unit = Compensator(k=1.0, zeros_hz=zeros, poles_hz=poles)
    magnitude = abs(unit.response(fc_hz) * plant.response(fc_hz) * plant.divider)
    comp = Compensator(k=1.0 / magnitude, zeros_hz=zeros, poles_hz=poles)

    pm = _wrap_deg(180.0 + math.degrees(cmath.phase(loop_gain(plant, comp, fc_hz))))
    feasible = pm >= pm_target_deg - PM_TOLERANCE_DEG and per_stage <= MAX_STAGE_LEAD_DEG

    return LoopDesign(
        stages=stages,
        label=TYPE_LABELS[stages],
        compensator=comp,
        pm_deg=pm,
        feasible=feasible,
        components=_components(comp, rin),
    )


def _components(comp: Compensator, rin: float) -> dict[str, float]:
    """Op-amp values for an inverting error amp, ``Ca = Zf/Zi``.

    Tipo I/II: ``Zi = Rin``, ``Zf = (Rf + 1/sCf) ∥ 1/sCp``. With ``Ct = Cf+Cp``:
    ``K = 1/(Rin·Ct)``, ``ωz = 1/(Rf·Cf)``, ``ωp = Ct/(Rf·Cf·Cp)``.

        Tipo I:  Ct = Cf = 1/(K·Rin).
        Tipo II: Cp = Ct·ωz/ωp, Cf = Ct − Cp, Rf = 1/(ωz·Cf).

    Tipo III adds ``Zi = Rin ∥ (Rg + 1/sCg)``, which gives the second zero and
    pole: ``ωz2 = 1/((Rin+Rg)·Cg)``, ``ωp2 = 1/(Rg·Cg)``, so
    ``Cg = (1/ωz2 − 1/ωp2)/Rin`` and ``Rg = 1/(ωp2·Cg)``.
    """
    ct = 1.0 / (comp.k * rin)
    if not comp.zeros_hz:
        return {"Cf": ct}
    wz = 2 * math.pi * comp.zeros_hz[0]
    wp = 2 * math.pi * comp.poles_hz[0]
    if wp <= wz * (1 + 1e-9):
        return {"Cf": ct}
    cp = ct * wz / wp
    cf = ct - cp
    rf = 1.0 / (wz * cf)
    values = {"Cf": cf, "Rf": rf, "Cp": cp}
    if len(comp.zeros_hz) < 2:
        return values
    wz2 = 2 * math.pi * comp.zeros_hz[1]
    wp2 = 2 * math.pi * comp.poles_hz[1]
    if wp2 <= wz2 * (1 + 1e-9):
        return {}
    cg = (1.0 / wz2 - 1.0 / wp2) / rin
    rg = 1.0 / (wp2 * cg)
    values.update({"Rg": rg, "Cg": cg})
    return values


def compare(plant: Plant, fc_hz: float, pm_target_deg: float, rin: float) -> list[LoopDesign]:
    """Design Tipo I, II and III for the same crossover and target."""
    return [design(plant, fc_hz, pm_target_deg, n, rin) for n in (0, 1, 2)]


def recommend(designs: list[LoopDesign]) -> LoopDesign:
    """Simplest type that meets the target; Tipo III when none does."""
    for candidate in designs:
        if candidate.feasible:
            return candidate
    return designs[-1]


def reason(plant: Plant, fc_hz: float, chosen: LoopDesign) -> str:
    """Why the chosen type fits this project."""
    fp = plant.load_pole_hz
    position = "abaixo" if fp < fc_hz else "acima"
    if not chosen.feasible:
        return (
            "Nenhum tipo atinge a margem alvo com este fc. "
            "Reduza fc ou o alvo de margem de fase."
        )
    if chosen.stages == 0:
        return (
            f"Polo da carga em {fp:.0f} Hz, {position} de fc = {fc_hz:.0f} Hz: "
            "a planta atrasa pouco a fase em fc, e o integrador sozinho dá a margem."
        )
    if chosen.stages == 1:
        return (
            f"Polo da carga em {fp:.0f} Hz, {position} de fc = {fc_hz:.0f} Hz: a planta "
            "atrasa a fase em fc. Um zero de avanço (Tipo II) recupera a margem."
        )
    return (
        "O avanço necessário passa do limite de um estágio "
        f"({MAX_STAGE_LEAD_DEG:.0f}°). O Tipo III divide o avanço em dois estágios."
    )


def warnings(plant: Plant, fc_hz: float, fsw_hz: float, chosen: LoopDesign) -> list[str]:
    """Practical checks on the chosen design."""
    notes: list[str] = []
    if fc_hz > fsw_hz / 5:
        notes.append(
            f"fc = {fc_hz:.0f} Hz passa de fsw/5 ({fsw_hz / 5:.0f} Hz): "
            "o modelo de amostragem deixa de valer."
        )
    vc = plant.ri * plant.ipk
    if vc > CONTROL_VOLTAGE_MAX:
        notes.append(
            f"Ri·Ipk = {vc:.2f} V passa de {CONTROL_VOLTAGE_MAX:g} V (faixa típica de "
            "controle por corrente de pico): reduza Ri."
        )
    cf = chosen.components.get("Cf")
    if cf is not None and cf < CF_MIN_PRACTICAL:
        ct = cf + chosen.components.get("Cp", 0.0)
        rin_suggested = (1.0 / (chosen.compensator.k * ct)) * (cf / CF_TARGET)
        rin_text = (
            f"{rin_suggested:.3g} Ω" if rin_suggested < 1e3 else f"{rin_suggested / 1e3:.3g} kΩ"
        )
        notes.append(
            f"Cf = {cf * 1e9:.3g} nF é pouco prático. Com Rin ≈ {rin_text}, "
            f"Cf fica perto de {CF_TARGET * 1e9:.0f} nF."
        )
    if plant.esr_zero_hz is None:
        notes.append("ESR = 0: o zero do ESR não entra na malha; confira o ESR real do capacitor.")
    return notes
