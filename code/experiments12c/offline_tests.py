"""Pytest-only provider/network guard; not imported by inference."""
from unittest.mock import patch

_guards = []


def pytest_configure(config):
    _guards.extend([patch('code.planner.pipeline.OllamaIntentProvider', return_value=None),
        patch('socket.create_connection', side_effect=AssertionError('Stage12C tests are offline'))])
    for guard in _guards:
        guard.start()


def pytest_unconfigure(config):
    for guard in reversed(_guards):
        guard.stop()
    _guards.clear()
