from __future__ import annotations

from sqlalchemy.engine import Engine

from hss_api.db.session import check_database_ready


def test_database_connectivity(engine: Engine) -> None:
    assert check_database_ready(engine) is True
