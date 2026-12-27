"""Unit tests for transformer identification from measured inductances (domain layer)."""

import math

import pytest

from partiu.domain.engineering.transformer_id import (
    Winding,
    classify,
    identify,
    ratio_label,
    turns_ratio,
    wire_imax,
)


def test_turns_ratio_is_sqrt_of_inductance_ratio():
    # Secondary has 1/4 of the primary inductance -> half the turns.
    assert turns_ratio(1.0, 0.25) == pytest.approx(0.5)


def test_turns_ratio_rejects_non_positive():
    with pytest.raises(ValueError):
        turns_ratio(0.0, 1.0)


def test_ratio_label_step_down_and_step_up():
    assert ratio_label(0.5) == "2 : 1"
    assert ratio_label(2.0) == "1 : 2"


def test_wire_imax_from_tabela_2():
    assert wire_imax(10) == pytest.approx(23.679)


def test_wire_imax_unknown_awg_raises():
    with pytest.raises(ValueError):
        wire_imax(99)


def test_classify_by_primary_inductance():
    assert classify(1.0)[0] == "rede (AC)"
    assert classify(1e-3)[0] == "flyback / HF"
    assert classify(30e-3)[0] == "indefinido"


def test_identify_flyback_without_awg_gives_voltages_and_no_power():
    result = identify(
        [Winding("P", 100e-6), Winding("S", 25e-6)],
        primary=0,
        vin=12.0,
    )
    assert result.kind == "flyback / HF"
    primary, secondary = result.windings
    assert primary.is_primary
    assert primary.turns_ratio == pytest.approx(1.0)
    assert secondary.turns_ratio == pytest.approx(0.5)
    assert secondary.voltage == pytest.approx(6.0)
    assert secondary.power is None
    assert result.max_power is None
    assert result.primary_current is None


def test_identify_mains_power_limited_by_secondary_awg():
    result = identify(
        [Winding("P", 1.0, awg=10), Winding("S", 0.25, awg=10)],
        primary=0,
        vin=220.0,
    )
    assert result.kind == "rede (AC)"
    secondary = result.windings[1]
    assert secondary.voltage == pytest.approx(110.0)
    assert secondary.power == pytest.approx(110.0 * 23.679)
    # Secondary power (2604.69 VA) is below the primary limit (5209.38 VA).
    assert result.max_power == pytest.approx(110.0 * 23.679)
    assert result.primary_current == pytest.approx(110.0 * 23.679 / 220.0)


def test_identify_multiple_secondaries_share_power():
    result = identify(
        [
            Winding("P", 1.0, awg=10),
            Winding("S1", 0.25, awg=10),
            Winding("S2", 0.25, awg=10),
        ],
        primary=0,
        vin=220.0,
    )
    per_secondary = 110.0 * 23.679
    assert result.max_power == pytest.approx(min(220.0 * 23.679, 2 * per_secondary))


def test_identify_rejects_invalid_input():
    with pytest.raises(ValueError):
        identify([Winding("P", 1e-3)], primary=0, vin=12.0)
    with pytest.raises(ValueError):
        identify([Winding("P", 1e-3), Winding("S", 1e-3)], primary=5, vin=12.0)
    with pytest.raises(ValueError):
        identify([Winding("P", 1e-3), Winding("S", 1e-3)], primary=0, vin=0.0)
    with pytest.raises(ValueError):
        identify([Winding("P", 0.0), Winding("S", 1e-3)], primary=0, vin=12.0)


def test_identify_ratio_matches_inductance_ratio_for_any_primary():
    result = identify(
        [Winding("A", 4e-3), Winding("B", 1e-3)],
        primary=1,
        vin=5.0,
    )
    assert result.windings[0].turns_ratio == pytest.approx(math.sqrt(4.0))
    assert result.windings[0].voltage == pytest.approx(10.0)
