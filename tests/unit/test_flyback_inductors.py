"""Unit tests for the flyback calculation from fixed inductors L1/L2."""

import math

import pytest

from partiu.domain.engineering.flyback import calculate, from_inductors

ARGS = dict(vin=12.0, vin_max=35.0, vout=5.0, iout=2.5, ripple=0.005,
            eta=0.70, freq=65e3)


def test_design_inductances_reproduce_peak_current_and_duty():
    design = calculate(duty=0.45, **ARGS)
    result = from_inductors(l1=design["L1"], l2=design["L2"], **ARGS)
    assert result["n"] == pytest.approx(design["n"])
    assert result["L1"] == pytest.approx(design["L1"])
    assert result["L2"] == pytest.approx(design["L2"])
    assert result["IL1_max"] == pytest.approx(design["IL1_max"])
    assert result["D"] == pytest.approx(design["D"])
    assert result["D2"] == pytest.approx(design["D2"])
    assert result["D3"] == pytest.approx(0.0, abs=1e-9)


def test_known_inductors_recalculate_n_duty_and_currents():
    result = from_inductors(l1=10e-6, l2=2.5e-6, **ARGS)
    pout = 5.0 * 2.5
    ipk = math.sqrt(2 * pout / (10e-6 * 65e3))
    duty = ipk * 10e-6 * 65e3 / 12.0
    d2 = 12.0 * duty / (2.0 * 5.0)
    assert result["n"] == pytest.approx(2.0)
    assert result["IL1_max"] == pytest.approx(ipk)
    assert result["D"] == pytest.approx(duty)
    assert result["D2"] == pytest.approx(d2)
    assert result["D3"] == pytest.approx(1 - duty - d2)
    assert result["Lm"] == pytest.approx(10e-6)
    assert result["IL2_max"] == pytest.approx(2.0 * ipk)
    assert result["IL2_rms"] == pytest.approx(2.0 * ipk * math.sqrt(d2 / 3))
    assert 0.5 * 10e-6 * ipk**2 * 65e3 == pytest.approx(pout)


def test_inductors_that_leave_dcm_are_rejected():
    with pytest.raises(ValueError, match="Fora de DCM"):
        from_inductors(l1=50e-6, l2=12.5e-6, **ARGS)


def test_inductance_with_duty_above_one_hundred_percent_is_rejected():
    with pytest.raises(ValueError, match="duty calculado"):
        from_inductors(l1=200e-6, l2=50e-6, **ARGS)


def test_inductors_must_be_positive():
    with pytest.raises(ValueError, match="L1 e L2"):
        from_inductors(l1=0.0, l2=2.5e-6, **ARGS)
