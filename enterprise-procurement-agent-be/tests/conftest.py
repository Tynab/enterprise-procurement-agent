import os
import tempfile
from pathlib import Path

# Settings are read when the app is imported, so the test environment goes in first.
_tmp = Path(tempfile.mkdtemp(prefix="procurement-tests-"))
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp / 'test.db'}"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-0123456789"
os.environ["PASSWORD_HASH_ITERATIONS"] = "1000"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["ALLOW_REGISTRATION"] = "true"
os.environ["OPENAI_API_KEY"] = ""
# Tests build the schema with create_all; test_migrations.py covers the migrations themselves.
os.environ["AUTO_MIGRATE"] = "false"
os.environ["REGISTRATION_EMAIL_DOMAINS"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from app import limits  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import DEMO_PASSWORD, seed  # noqa: E402

REQUESTER = "mai.nguyen@acme.local"
PROCUREMENT = "minh.tran@acme.local"
APPROVER = "lan.pham@acme.local"


@pytest.fixture(autouse=True)
def fresh_database():
    # purchase_requests and quotes point at each other; break the cycle before dropping.
    if inspect(engine).has_table("purchase_requests"):
        with engine.begin() as connection:
            connection.execute(text("UPDATE purchase_requests SET selected_quote_id = NULL"))
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed(session)
    limits.reset_all()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def requester(client):
    return login(client, REQUESTER)


@pytest.fixture
def procurement(client):
    return login(client, PROCUREMENT)


@pytest.fixture
def approver(client):
    return login(client, APPROVER)


def new_request(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    body = {
        "title": "Laptop cho team Product",
        "category": "laptop",
        "quantity": 4,
        "estimated_amount": 100_000_000,
        "cost_center": "PRODUCT",
        "business_justification": "Trang bị cho nhân sự mới trong quý này.",
    }
    body.update(overrides)
    response = client.post("/api/requests", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()
