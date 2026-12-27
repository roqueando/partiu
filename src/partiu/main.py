"""Composition root — the only place that wires concrete adapters to the GUI."""

from __future__ import annotations

from .adapters.mouser import MouserCatalog, resolve_api_key
from .adapters.persistence import (
    EDITION_PROFESSIONAL,
    UserSettings,
    get_data_dir,
    get_database_file,
    get_edition,
)
from .adapters.professional_repository import ProfessionalRepository
from .adapters.sqlite_repository import SqliteRepository


def main() -> int:
    """Run the Partiu application."""
    data_dir = get_data_dir()
    edition = get_edition()
    database_file = get_database_file(data_dir, edition)
    repository = SqliteRepository(database_file)
    professional = (
        ProfessionalRepository(database_file)
        if edition == EDITION_PROFESSIONAL
        else None
    )
    settings = UserSettings(data_dir)
    mouser = MouserCatalog(api_key=lambda: resolve_api_key(settings))

    try:
        from .gui.app import PartiuApp

        app = PartiuApp(
            db=repository,
            data_dir=data_dir,
            settings=settings,
            mouser=mouser,
            edition=edition,
            professional=professional,
        )
        app.mainloop()
    finally:
        if professional is not None:
            professional.close()
        repository.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
