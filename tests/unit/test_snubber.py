import pytest

from partiu.domain.engineering.snubber import rcd_clamp


def _clamp(**overrides):
    args = dict(ipk=2.0, llk=10e-6, n=3.0, vout=5.0, vin_max=35.0,
                vcl_ratio=2.0, freq=65e3, ripple=0.05)
    args.update(overrides)
    return rcd_clamp(**args)


def test_clamp_voltage_is_ratio_times_reflected_voltage():
    r = _clamp()
    assert r["Vr"] == pytest.approx(15.0)
    assert r["Vcl"] == pytest.approx(30.0)


def test_resistor_absorbs_the_leakage_energy_with_clamp_overshoot():
    r = _clamp()
    e = 0.5 * 10e-6 * 2.0**2
    assert r["E_lk"] == pytest.approx(e)
    assert r["P_R"] == pytest.approx(e * 65e3 * 30 / (30 - 15))
    assert r["R"] == pytest.approx(30**2 / r["P_R"])


def test_capacitor_keeps_the_ripple_target():
    r = _clamp()
    assert r["dV"] == pytest.approx(0.05 * 30)
    assert r["C"] == pytest.approx(r["E_lk"] / (30 * r["dV"]))


def test_peak_drain_voltage_adds_clamp_to_vin_max():
    r = _clamp()
    assert r["Vds_pico"] == pytest.approx(35 + 30)
    assert r["V_diodo"] == pytest.approx(30)


def test_clamp_must_exceed_reflected_voltage():
    with pytest.raises(ValueError, match="maior que 1"):
        _clamp(vcl_ratio=1.0)


def test_ripple_must_be_a_fraction():
    with pytest.raises(ValueError, match="entre 0 e 100"):
        _clamp(ripple=1.5)
