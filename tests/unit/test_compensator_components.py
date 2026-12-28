import cmath
import math

import pytest

from partiu.domain.engineering.control_loop import Plant, design


def _plant():
    return Plant(vout=5.0, ipk=6.6, ri=0.2, rl=2.0, c=100e-6, esr=0.05, vref=2.5)


def _circuit_gain(components, rin, stages, f_hz):
    """Ca = Zf/Zi computed from the component values, as built on the op-amp."""
    s = 1j * 2 * math.pi * f_hz
    if stages == 0:
        zf = 1 / (s * components["Cf"])
    else:
        za = components["Rf"] + 1 / (s * components["Cf"])
        zb = 1 / (s * components["Cp"])
        zf = za * zb / (za + zb)
    if stages == 2:
        zg = components["Rg"] + 1 / (s * components["Cg"])
        zi = rin * zg / (rin + zg)
    else:
        zi = rin
    return zf / zi


@pytest.mark.parametrize("stages", [0, 1, 2])
def test_component_values_rebuild_the_designed_compensator(stages):
    rin = 10e3
    result = design(_plant(), 6500.0, 60.0, stages, rin)
    for f in (50.0, 500.0, 2000.0, 6500.0, 20000.0):
        expected = result.compensator.response(f)
        actual = _circuit_gain(result.components, rin, stages, f)
        assert abs(actual - expected) / abs(expected) < 1e-6


def test_tipo_iii_gives_every_component_value():
    result = design(_plant(), 6500.0, 60.0, 2, 10e3)
    assert set(result.components) == {"Cf", "Rf", "Cp", "Rg", "Cg"}
    assert all(value > 0 for value in result.components.values())
