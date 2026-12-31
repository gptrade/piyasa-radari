import pytest

from radar import http


@pytest.fixture(autouse=True)
def _reset_dead_hosts():
    """Devre kesici durumu testler arasında taşınmasın."""
    http.DEAD.clear()
    yield
    http.DEAD.clear()
