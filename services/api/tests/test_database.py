from collections.abc import Callable

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from rxassist_api.main import create_app

pytestmark = pytest.mark.integration


def test_ready_follows_the_migration_state(
    empty_database: str, use_database: Callable[[str], None], alembic_config: Config
) -> None:
    use_database(empty_database)

    with TestClient(create_app()) as client:
        before = client.get("/ready")
        command.upgrade(alembic_config, "head")
        migrated = client.get("/ready")
        command.downgrade(alembic_config, "base")
        reverted = client.get("/ready")

    assert (before.status_code, before.json()["checks"]["database"]) == (503, "not_migrated")
    assert (migrated.status_code, migrated.json()) == (
        200,
        {
            "status": "ready",
            "checks": {"database": "ok", "word_search": "unavailable", "cache": "unavailable"},
            "cache_use": None,
        },
    )
    assert reverted.status_code == 503
