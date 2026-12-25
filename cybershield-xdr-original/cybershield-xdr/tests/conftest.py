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
