from partiu.gui.formatting import format_brl


def test_money_uses_brazilian_separators():
    assert format_brl(0) == "R$ 0,00"
    assert format_brl(1234.5) == "R$ 1.234,50"
    assert format_brl(1234567.89) == "R$ 1.234.567,89"
