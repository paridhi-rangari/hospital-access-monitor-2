import os

os.environ.setdefault("JWT_SECRET", "test-secret-for-automated-tests-only-1234")

from fastapi.testclient import TestClient

from backend.app.hashing import GENESIS, compute_hash
from backend.app.main import app

ROW = (GENESIS, 1, 2, 3, "view", "2026-01-01 10:00:00", "10.0.0.1", False)
client = TestClient(app)


def test_hash_is_repeatable():
    assert compute_hash(*ROW) == compute_hash(*ROW)


def test_editing_a_row_changes_its_hash():
    edited = (*ROW[:4], "export", *ROW[5:])
    assert compute_hash(*ROW) != compute_hash(*edited)


def test_protected_routes_need_login():
    for path in ["/stats", "/alerts", "/logs", "/integrity/verify", "/patients/1"]:
        assert client.get(path).status_code == 401


def test_dashboard_loads():
    assert client.get("/").status_code == 200
