import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database.base import Base
from app.database.seed import seed_initial_metadata
from app.database.session import get_db
from app.main import app


@pytest.fixture()
def test_db():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_neertrix.db"
        engine = create_engine(
            f"sqlite:///{db_path.as_posix()}",
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _fk(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.close()

        Base.metadata.create_all(bind=engine)
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
        db = TestingSessionLocal()
        seed_initial_metadata(db, preload_network=False)
        try:
            yield db, TestingSessionLocal
        finally:
            db.close()
            engine.dispose()


@pytest.fixture()
def client(test_db):
    _db, TestingSessionLocal = test_db

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    settings.ENABLE_BACKGROUND_SCHEDULER = False
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def login_token(client: TestClient, username: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    token = login_token(client, settings.ADMIN_USERNAME, settings.ADMIN_PASSWORD)
    return {"Authorization": f"Bearer {token}"}
