"""For every test: sign-in answers come at once (tests/test_guard.py turns the wait back on)."""
import pytest

from bot import guard


@pytest.fixture(autouse=True)
def _no_steady_wait(monkeypatch):
    monkeypatch.setattr(guard, "STEADY_SECONDS", 0.0)
