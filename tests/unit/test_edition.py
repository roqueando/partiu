from partiu.adapters.persistence import (
    EDITION_FILE,
    EDITION_PROFESSIONAL,
    EDITION_STANDARD,
    get_database_file,
    get_edition,
)


def test_each_edition_has_its_own_database(tmp_path):
    standard = get_database_file(tmp_path, EDITION_STANDARD)
    professional = get_database_file(tmp_path, EDITION_PROFESSIONAL)
    assert standard == tmp_path / "partiu.db"
    assert professional == tmp_path / "partiu-professional.db"


def test_missing_file_defaults_to_standard(tmp_path):
    assert get_edition(tmp_path) == EDITION_STANDARD


def test_reads_professional(tmp_path):
    (tmp_path / EDITION_FILE).write_text("professional", encoding="utf-8")
    assert get_edition(tmp_path) == EDITION_PROFESSIONAL


def test_tolerates_whitespace_and_case(tmp_path):
    (tmp_path / EDITION_FILE).write_text(" Professional\r\n", encoding="utf-8")
    assert get_edition(tmp_path) == EDITION_PROFESSIONAL


def test_unknown_value_defaults_to_standard(tmp_path):
    (tmp_path / EDITION_FILE).write_text("enterprise", encoding="utf-8")
    assert get_edition(tmp_path) == EDITION_STANDARD
