import asyncio
import os
import sys
from pathlib import Path

import httpx
import pytest

# Must be configured BEFORE any `app.*` import so SQLAlchemy binds strictly to :memory:
os.environ["APP_ENV"] = "development"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["LOCAL_SQLITE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["AUTO_FALLBACK_SQLITE"] = "false"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.core.config import settings  # noqa: E402
from app.core.redis import cache_store  # noqa: E402
from app.core.security import reset_rate_limiters  # noqa: E402
from app.seeds.run_seed import ensure_database_seeded  # noqa: E402
from tests.fake_gemini import OfflineGeminiAsyncClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def initialize_isolated_test_db() -> None:
    """Create schema and seed curriculum once inside SQLite :memory:."""

    async def _setup() -> None:
        await cache_store.initialize()
        await ensure_database_seeded()

    asyncio.run(_setup())


@pytest.fixture(autouse=True)
def reset_security_state_between_tests() -> None:
    """Ensure in-memory rate-limit buckets do not bleed across test functions."""
    reset_rate_limiters()


@pytest.fixture(autouse=True)
def offline_gemini_by_default(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Use deterministic offline Gemini stub by default unless @pytest.mark.live_gemini is set."""
    if request.node.get_closest_marker("live_gemini") is not None:
        return
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "offline-deterministic-test-key")
    monkeypatch.setattr(httpx, "AsyncClient", OfflineGeminiAsyncClient)
