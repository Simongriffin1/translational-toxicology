"""CLI entry: seed development organizations and users."""

from __future__ import annotations

import sys

from hss_api.config import clear_settings_cache, get_settings
from hss_api.db.seed import ORG_A_ID, seed_development_data
from hss_api.db.session import configure_engine, get_session_factory, reset_engine_state
from hss_api.logging import configure_logging, get_logger


def main() -> int:
    clear_settings_cache()
    reset_engine_state()
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger(__name__)

    if settings.app_env == "production":
        logger.error("seed_refused_production")
        return 1

    configure_engine(settings)
    session = get_session_factory()()
    try:
        seed_development_data(session, settings)
    except Exception:
        logger.exception("seed_failed")
        return 1
    finally:
        session.close()

    logger.info(
        "seed_complete",
        org_a_id=str(ORG_A_ID),
        default_user=settings.dev_auth_default_user_email,
    )
    print(f"Seeded development data. Example org id: {ORG_A_ID}")
    print(f"Auth: Authorization: Bearer dev:scientist@example.com ; X-Organization-Id: {ORG_A_ID}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
