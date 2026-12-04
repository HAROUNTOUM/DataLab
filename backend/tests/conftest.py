import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-jwt-secret-at-least-32-bytes-long!!"
os.environ["FLAG_PEPPER"] = "test-pepper-at-least-32-bytes-long-xxxxx"
os.environ["ENV"] = "test"
os.environ["BREAK_ENABLED"] = "false"  # tests run at any hour; the break has its own test
os.environ["HINT_COSTS"] = "10,20"  # the tests of hint pricing; free hints have their own tests
os.environ["KEY_ENCRYPTION_SECRET"] = "KhpNXpPZ0gM2c7a0xJt4a6oP3sQm1m6c0R0o3yJQ7k8="
os.environ.pop("TOKENROUTER_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.deps import get_db  # noqa: E402
from app.db import Base  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.accounts import create_participant  # noqa: E402
from app.services.rate_limit import reset_all_limiters  # noqa: E402

PEPPER = os.environ["FLAG_PEPPER"]
TEST_FLAGS = {i: f"TEST{{level_{i}}}" for i in range(1, 10)}
TEST_FLAGS[10] = "TEST{final_level}"
PASSWORD = "correct-horse-battery"


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session


@pytest.fixture()
def make_participant(db):
    counter = {"n": 0}

    def _make(email: str | None = None):
        counter["n"] += 1
        return create_participant(
            db,
            email=email or f"user{counter['n']}@example.com",
            display_name=f"User {counter['n']}",
            password=PASSWORD,
        )

    return _make


@pytest.fixture()
def client(engine, db):
    reset_all_limiters()
    app = create_app()
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _override():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
