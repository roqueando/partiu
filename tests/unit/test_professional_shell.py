import tkinter as tk

import pytest

from partiu.adapters.persistence import EDITION_PROFESSIONAL, EDITION_STANDARD
from partiu.gui.workspaces import WORKSPACES


def test_workspace_keys_are_unique():
    keys = [ws.key for ws in WORKSPACES]
    assert keys == ["painel", "cadastros", "projetos", "reparos", "orcamentos", "empresa"]


@pytest.fixture
def make_app(tmp_db, tmp_path):
    from partiu.adapters.professional_repository import ProfessionalRepository
    from partiu.gui.app import PartiuApp

    professional = ProfessionalRepository(tmp_path / "partiu-professional.db")
    apps = []

    def factory(edition):
        try:
            app = PartiuApp(
                db=tmp_db,
                data_dir=tmp_path,
                edition=edition,
                professional=professional,
            )
        except tk.TclError as exc:
            pytest.skip(f"tkinter display unavailable: {exc}")
        apps.append(app)
        return app

    yield factory
    for app in apps:
        app.destroy()
    professional.close()


def test_professional_shows_workspaces(make_app):
    app = make_app(EDITION_PROFESSIONAL)
    assert list(app._nav_buttons) == [ws.key for ws in WORKSPACES]
    assert app._views["painel"] is not None


def test_professional_starts_on_painel(make_app):
    from partiu.gui.views.painel import PainelView

    app = make_app(EDITION_PROFESSIONAL)
    assert list(app._views) == ["painel"]
    assert isinstance(app._views["painel"], PainelView)


def test_cadastros_has_one_tab_per_registry(make_app):
    app = make_app(EDITION_PROFESSIONAL)
    app.show_view("cadastros")
    view = app._views["cadastros"]
    notebook = view.winfo_children()[0]
    tabs = [notebook.tab(t, "text") for t in notebook.tabs()]
    assert tabs == ["Parâmetros", "Clientes", "Serviços", "Materiais"]


def test_standard_keeps_parts_navigation(make_app):
    app = make_app(EDITION_STANDARD)
    assert list(app._nav_buttons) == ["parts", "stock", "locations"]
    assert list(app._views) == ["parts"]
