"""Unit tests for the flyback DCM calculator (domain layer)."""

import math

import pytest

from partiu.domain.engineering.flyback import calculate, defaults


def _run(**overrides):
    args = dict(vin=12.0, vin_max=35.0, vout=5.0, iout=2.5, ripple=0.005,
                eta=0.70, duty=0.45, freq=65e3)
    args.update(overrides)
    return calculate(**args)


def test_calculate_defaults_returns_expected_shapes():
    d = defaults()
    result = calculate(
        vin=d["vin"],
        vin_max=d["vin_max"],
        vout=d["vout"],
        iout=d["iout"],
        ripple=d["ripple"] / 100,
        eta=d["eta"] / 100,
        duty=d["duty"] / 100,
        freq=d["freq"] * 1000,
    )
    assert isinstance(result["n"], float)
    assert result["n"] > 0
    assert result["Pout"] == 12.5
    assert abs(result["Pin"] - 12.5 / 0.70) < 1e-9
    assert result["Lm"] > 0
    assert result["C"] > 0


def test_calculate_rejects_bad_inputs():
    with pytest.raises(ValueError):
        _run(vin=0)


def test_defaults_are_ui_units():
    d = defaults()
    assert d["vin"] == 12.0
    assert 0 < d["duty"] < 100
    assert 0 < d["eta"] <= 100


def test_primary_peak_current_uses_input_power():
    r = _run()
    assert r["IL1_max"] == pytest.approx(2 * r["Pin"] / (12.0 * 0.45))


def test_magnetizing_inductance_stores_input_energy_each_cycle():
    r = _run()
    assert r["Lm"] == pytest.approx((12.0 * 0.45) ** 2 / (2 * r["Pin"] * 65e3))
    assert 0.5 * r["Lm"] * r["IL1_max"] ** 2 * 65e3 == pytest.approx(r["Pin"])


def test_l1_is_magnetizing_inductance_and_l2_is_referred_to_secondary():
    r = _run()
    assert r["L1"] == pytest.approx(r["Lm"])
    assert r["L2"] == pytest.approx(r["Lm"] / r["n"] ** 2)


def test_secondary_current_is_turns_ratio_times_primary_current():
    r = _run()
    assert r["IL2_max"] == pytest.approx(r["n"] * r["IL1_max"])
    assert 0.5 * r["L2"] * r["IL2_max"] ** 2 * 65e3 == pytest.approx(r["Pin"])


def test_turns_ratio_gives_the_idle_time_target():
    r = _run()
    assert r["n"] == pytest.approx(12.0 * 0.45 / (5.0 * (1 - 0.45 - 0.10)))
    assert r["D2"] == pytest.approx(12.0 * 0.45 / (r["n"] * 5.0))
    assert r["D3"] == pytest.approx(0.10)


def test_high_output_voltage_gives_fractional_turns_ratio_and_larger_secondary_inductance():
    low = _run()
    high = _run(vout=100.0, iout=0.125)
    assert high["Pout"] == pytest.approx(low["Pout"])
    assert high["n"] < 1
    assert high["D3"] == pytest.approx(0.10)
    assert high["Lm"] == pytest.approx(low["Lm"])
    assert high["L1"] == pytest.approx(high["Lm"])
    assert high["L2"] > high["L1"]
    assert high["L2"] == pytest.approx(high["Lm"] / high["n"] ** 2)
    assert high["L2"] != pytest.approx(high["L1"])


def test_duty_at_vin_max_keeps_peak_current():
    r = _run()
    assert r["D_min"] == pytest.approx(12.0 * 0.45 / 35.0)


def test_secondary_rms_and_capacitor_ripple_current():
    r = _run()
    assert r["IL2_rms"] == pytest.approx(r["IL2_max"] * math.sqrt(r["D2"] / 3))
    assert r["IC_rms"] == pytest.approx(math.sqrt(r["ID_rms"] ** 2 - 2.5 ** 2))


def test_output_capacitor_discharges_during_on_time():
    r = _run(ripple=0.01)
    assert r["C"] == pytest.approx(2.5 * 0.45 / (5.0 * 0.01 * 65e3))
