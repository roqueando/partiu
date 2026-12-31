from partiu.domain.orcamento import budget_labor_parameter
from partiu.domain.parametros import PARAM_HORA_ELETRICO, PARAM_HORA_ENG, PARAM_HORA_REPARO


def test_labour_rate_follows_frente_and_modalidade():
    assert budget_labor_parameter("Eletrônica industrial", "Reparo") == PARAM_HORA_REPARO
    assert budget_labor_parameter("Eletrônica industrial", "Retrofit") == PARAM_HORA_ENG
    assert budget_labor_parameter("Elétrica residencial/comercial", "Reparo") == PARAM_HORA_ELETRICO
