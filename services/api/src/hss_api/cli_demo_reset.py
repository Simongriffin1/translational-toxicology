"""CLI: delete fictional liver-candidate demo rows."""

from __future__ import annotations

import sys

from hss_api.config import clear_settings_cache, get_settings
from hss_api.db.demo_seed import reset_demo
from hss_api.db.session import configure_engine, get_session_factory, reset_engine_state
from hss_api.logging import configure_logging, get_logger


def main() -> int:
    clear_settings_cache()
    reset_engine_state()
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger(__name__)

    configure_engine(settings)
    session = get_session_factory()()
    try:
        deleted = reset_demo(session, settings)
    except Exception:
        logger.exception("demo_reset_failed")
        return 1
    finally:
        session.close()

    logger.info("demo_reset_complete", deleted_projects=deleted)
    print(f"Demo reset complete. Deleted projects: {deleted}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
