import pytest

from partiu.domain import calculadoras

FLYBACK = {
    "topologia": "Flyback",
    "vin_min": 9,
    "vin_max": 14,
    "vin_nom": 12,
    "vout": 24,
    "iout": 2.5,
    "eficiencia": 0.9,
    "fsw": 60,
    "ripple_corrente": 0.3,
    "ripple_tensao": 0.01,
    "np_ns": 1,
    "margem_vds": 0.3,
}

INVERTER = {
    "topologia": "Ponte completa",
    "barramento": 170,
    "tensao_ac": 127,
    "va": 500,
    "fator_potencia": 0.9,
    "eficiencia": 0.9,
    "modulacao": 0.9,
    "fpwm": 20,
    "fout": 60,
    "indutor": 1000,
    "capacitor": 2.2,
}


# Values cached in the spreadsheet for its default inputs.
def test_flyback_matches_spreadsheet():
    r = calculadoras.dc_dc(FLYBACK)
    assert r["potencia_saida"] == pytest.approx(60)
    assert r["potencia_entrada"] == pytest.approx(66.6666, rel=1e-4)
    assert r["perdas"] == pytest.approx(6.6666, rel=1e-4)
    assert r["corrente_entrada_min"] == pytest.approx(7.4074, rel=1e-4)
    assert r["duty"] == pytest.approx(2 / 3)
    assert r["esforco_vds"] == pytest.approx(49.4)
    assert r["ripple_corrente_alvo"] == pytest.approx(2.2222, rel=1e-4)
    assert r["indutancia_uh"] == 0
    assert r["capacitancia_uf"] == 0


def test_buck_gives_inductor_and_capacitor():
    buck = {**FLYBACK, "topologia": "Buck", "vin_nom": 36, "vout": 12, "vin_max": 40}
    r = calculadoras.dc_dc(buck)
    assert r["indutancia_uh"] > 0
    assert r["capacitancia_uf"] > 0
    assert r["alerta"].startswith("Pré-dimensionamento parcial")


def test_out_of_scope_topology_has_alert_and_zero_duty():
    r = calculadoras.dc_dc({**FLYBACK, "topologia": "Forward"})
    assert r["duty"] == 0
    assert r["alerta"] == calculadoras.DC_ALERT_OUT_OF_SCOPE


def test_inverter_matches_spreadsheet():
    r = calculadoras.inverter(INVERTER)
    assert r["potencia_ativa"] == pytest.approx(450)
    assert r["corrente_saida"] == pytest.approx(3.937, rel=1e-4)
    assert r["vdc_min"] == pytest.approx(199.561, rel=1e-4)
    assert r["corrente_barramento"] == pytest.approx(2.941, rel=1e-4)
    assert r["perdas"] == pytest.approx(50)
    assert r["ressonancia_hz"] == pytest.approx(339.319, rel=1e-4)
    assert r["relacao_fsw_fout"] == pytest.approx(333.333, rel=1e-4)
    assert r["margem_barramento"] == pytest.approx(-0.14813, rel=1e-4)
    assert r["checagem"] == calculadoras.INVERTER_INSUFFICIENT


def test_inverter_with_enough_bus_is_ok():
    r = calculadoras.inverter({**INVERTER, "barramento": 400})
    assert r["checagem"] == calculadoras.INVERTER_OK


def test_zero_inputs_do_not_divide_by_zero():
    r = calculadoras.dc_dc({**FLYBACK, "eficiencia": 0, "vin_min": 0})
    assert r["potencia_entrada"] == 0
    assert r["corrente_entrada_min"] == 0
