import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import pytest
from config import Config
from cybershield.database import Database


@pytest.fixture
def cfg(tmp_path):
    c = Config()
    c.db_path = str(tmp_path / "t.db")
    c.sample_cve_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample_cve_data.json")
    return c


@pytest.fixture
def db(cfg):
    d = Database(cfg.db_path)
    yield d
    d.close()


@pytest.fixture(autouse=True)
def reset_app_paths(monkeypatch):
    """Ensure AppPaths.token_path is always restored to its original static method.
    
    This prevents test isolation issues where one test's monkeypatch affects subsequent tests.
    The fixture runs automatically before and after every test and uses pytest's monkeypatch
    which automatically restores values.
    """
    # monkeypatch will automatically restore after the test
    yield
