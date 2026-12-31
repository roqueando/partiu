"""Unit tests for the flyback feedback-loop design (domain layer)."""

import cmath
import math

import pytest

from partiu.domain.engineering.control_loop import (
    Plant,
    compare,
    design,
    loop_gain,
    plant_from_converter,
    recommend,
    reason,
    warnings,
)


def _plant() -> Plant:
    return plant_from_converter(
        vout=5.0, rl=2.0, c=470e-6, pin=17.86, l1=15e-6,
        freq=65e3, ri=1.0, esr=0.05, vref=2.5,
    )


def test_ipk_from_dcm_energy_balance():
    plant = _plant()
    # Pin = ½·L·Ipk²·fs
    assert 0.5 * 15e-6 * plant.ipk**2 * 65e3 == pytest.approx(17.86)


def test_load_pole_and_esr_zero():
    plant = _plant()
    assert plant.load_pole_hz == pytest.approx(1 / (math.pi * 2.0 * 470e-6))
    assert plant.esr_zero_hz == pytest.approx(1 / (2 * math.pi * 0.05 * 470e-6))


def test_no_esr_zero_when_esr_is_zero():
    plant = plant_from_converter(
        vout=5.0, rl=2.0, c=470e-6, pin=17.86, l1=15e-6,
        freq=65e3, ri=1.0, esr=0.0, vref=2.5,
    )
    assert plant.esr_zero_hz is None


def test_plant_rejects_invalid_values():
    with pytest.raises(ValueError):
        Plant(vout=5.0, ipk=0.0, ri=1.0, rl=2.0, c=1e-4, esr=0.0, vref=2.5)
    with pytest.raises(ValueError):
        Plant(vout=5.0, ipk=1.0, ri=1.0, rl=2.0, c=1e-4, esr=-0.1, vref=2.5)


def test_crossover_gain_is_unity_for_every_type():
    plant = _plant()
    fc = 6500.0
    for d in compare(plant, fc, 60.0, rin=10e3):
        assert abs(loop_gain(plant, d.compensator, fc)) == pytest.approx(1.0, rel=1e-9)


def test_reported_phase_margin_matches_loop_phase():
    plant = _plant()
    fc = 6500.0
    d = design(plant, fc, 60.0, stages=1, rin=10e3)
    phase = math.degrees(cmath.phase(loop_gain(plant, d.compensator, fc)))
    assert d.pm_deg == pytest.approx(phase + 180.0, abs=1e-6)


def test_type_ii_reaches_target_when_type_i_does_not():
    plant = _plant()
    fc = 6500.0
    type_i, type_ii, type_iii = compare(plant, fc, 60.0, rin=10e3)
    assert not type_i.feasible
    assert type_ii.feasible
    assert type_ii.pm_deg == pytest.approx(60.0, abs=1e-6)
    assert type_iii.feasible
    assert recommend([type_i, type_ii, type_iii]) is type_ii


def test_type_i_recommended_when_load_pole_is_far_above_crossover():
    # Heavy load (small RL): fp = 1/(π·RL·C) ≈ 637 Hz sits well above fc = 100 Hz.
    plant = plant_from_converter(
        vout=5.0, rl=0.5, c=1000e-6, pin=17.86, l1=15e-6,
        freq=65e3, ri=1.0, esr=0.0, vref=2.5,
    )
    designs = compare(plant, 100.0, 60.0, rin=10e3)
    assert designs[0].feasible
    assert recommend(designs) is designs[0]


def test_type_ii_components_match_op_amp_relations():
    plant = _plant()
    rin = 10e3
    d = design(plant, 6500.0, 60.0, stages=1, rin=rin)
    cf, rf, cp = d.components["Cf"], d.components["Rf"], d.components["Cp"]
    ct = cf + cp
    wz = 2 * math.pi * d.compensator.zeros_hz[0]
    wp = 2 * math.pi * d.compensator.poles_hz[0]
    assert d.compensator.k == pytest.approx(1.0 / (rin * ct))
    assert 1 / (rf * cf) == pytest.approx(wz)
    assert ct / (rf * cf * cp) == pytest.approx(wp)


def test_type_iii_has_component_values():
    d = design(_plant(), 6500.0, 60.0, stages=2, rin=10e3)
    assert set(d.components) == {"Cf", "Rf", "Cp", "Rg", "Cg"}
    assert len(d.compensator.zeros_hz) == 2


def test_reason_and_warnings_are_produced():
    plant = _plant()
    d = design(plant, 6500.0, 60.0, stages=1, rin=10e3)
    assert "zero de avanço" in reason(plant, 6500.0, d)
    notes = warnings(plant, 20000.0, 65000.0, d)
    assert any("fsw/5" in note for note in notes)


def test_small_feedback_capacitor_suggests_new_rin():
    plant = _plant()
    d = design(plant, 6500.0, 60.0, stages=1, rin=10e3)
    assert d.components["Cf"] < 1e-9
    notes = warnings(plant, 6500.0, 65000.0, d)
    assert any("Rin ≈" in note for note in notes)


def test_control_voltage_warning_when_ri_is_high():
    plant = plant_from_converter(
        vout=5.0, rl=2.0, c=470e-6, pin=17.86, l1=15e-6,
        freq=65e3, ri=1.0, esr=0.05, vref=2.5,
    )
    d = design(plant, 6500.0, 60.0, stages=1, rin=10e3)
    assert any("reduza Ri" in note for note in warnings(plant, 6500.0, 65000.0, d))


def test_design_rejects_invalid_arguments():
    plant = _plant()
    with pytest.raises(ValueError):
        design(plant, 6500.0, 60.0, stages=3, rin=10e3)
    with pytest.raises(ValueError):
        design(plant, 0.0, 60.0, stages=1, rin=10e3)
    with pytest.raises(ValueError):
        design(plant, 6500.0, 200.0, stages=1, rin=10e3)
