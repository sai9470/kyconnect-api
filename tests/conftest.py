import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

TEST_DB = Path(__file__).resolve().parent / "_test.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["SECRET_KEY"] = "test-secret"

from app.infrastructure.db.base import Base
from app.infrastructure.db import session as db_session
from app.infrastructure.db.session import get_db
from app.main import app
from app.application.seed import seed_if_empty

# Re-bind app engine to the test file DB (module may have bound earlier)
engine = create_engine(
    f"sqlite:///{TEST_DB}",
    connect_args={"check_same_thread": False},
)
db_session.engine = engine
db_session.SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    session = db_session.SessionLocal()
    # clean + reseed each test for isolation
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()
    seed_if_empty(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db) -> Generator[TestClient, None, None]:
    def _override_get_db():
        session = db_session.SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_header(client: TestClient):
    def _login(email: str = "recruiter@kyconnect.demo", role: str = "Recruiter") -> dict:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Password123!", "role": role},
        )
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _login
