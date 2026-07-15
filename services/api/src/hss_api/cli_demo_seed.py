"""CLI: seed fictional liver-candidate demo (guarded by APP_ENV / DEMO_SEED_ENABLED)."""

from __future__ import annotations

import sys

from hss_api.config import clear_settings_cache, get_settings
from hss_api.db.demo_seed import DEMO_PROJECT_ID, seed_demo
from hss_api.db.seed import ORG_A_ID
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
        result = seed_demo(session, settings, replace=True)
    except Exception:
        logger.exception("demo_seed_failed")
        return 1
    finally:
        session.close()

    logger.info(
        "demo_seed_complete",
        project_id=str(result.project_id),
        candidate_a=str(result.candidate_a_id),
        candidate_b=str(result.candidate_b_id),
    )
    print(f"Demo seeded. Project id: {DEMO_PROJECT_ID}")
    print(f"Org: {ORG_A_ID}")
    print("Auth: Authorization: Bearer dev:scientist@example.com")
    print(f"X-Organization-Id: {ORG_A_ID}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
