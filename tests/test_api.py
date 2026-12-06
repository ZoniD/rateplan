from pathlib import Path
from typing import Any

import pytest
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from rateplan.api import create_app
from rateplan.config import Settings
from rateplan.database import ProjectRepository
from rateplan.invoicing import InvoiceDraft, InvoicingError, MockInvoiceClient

KEY = {"X-API-Key": "test-key"}


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        api_key="test-key",
        database_path=tmp_path / "test.db",
        host="127.0.0.1",
        port=5000,
        economic_mode="mock",
    )


@pytest.fixture
def client(settings: Settings) -> FlaskClient:
    return create_app(settings, MockInvoiceClient()).test_client()


def test_health_needs_no_key(client: FlaskClient) -> None:
    assert client.get("/health").status_code == 200


def test_missing_api_key_gives_401(client: FlaskClient) -> None:
    assert client.get("/projects").status_code == 401


def test_create_and_get_project(client: FlaskClient, example_payload: dict[str, Any]) -> None:
    created = client.post("/projects", json=example_payload, headers=KEY)
    assert created.status_code == 201
    body = created.get_json()
    assert body["total_fee"] == "4790000.00"

    fetched = client.get(f"/projects/{body['id']}", headers=KEY)
    assert fetched.status_code == 200
    assert len(fetched.get_json()["installments"]) == 22


def test_invalid_project_gives_400(client: FlaskClient) -> None:
    response = client.post("/projects", json={"name": ""}, headers=KEY)
    assert response.status_code == 400
    assert response.get_json()["error"] == "Ugyldigt input"


def test_unknown_project_gives_404(client: FlaskClient) -> None:
    assert client.get("/projects/999", headers=KEY).status_code == 404


def test_bad_month_gives_400(client: FlaskClient) -> None:
    assert client.get("/installments?month=marts", headers=KEY).status_code == 400


def test_invoice_flow(client: FlaskClient, example_payload: dict[str, Any]) -> None:
    project_id = client.post("/projects", json=example_payload, headers=KEY).get_json()["id"]
    rates = client.get("/installments?month=2026-11", headers=KEY).get_json()
    assert len(rates) == 1

    first = client.post(f"/installments/{rates[0]['id']}/invoice", headers=KEY)
    assert first.status_code == 201
    assert first.get_json()["invoice_number"] == "MOCK-1"

    again = client.post(f"/installments/{rates[0]['id']}/invoice", headers=KEY)
    assert again.status_code == 409

    locked = client.delete(f"/projects/{project_id}", headers=KEY)
    assert locked.status_code == 409


def test_invoicing_failure_gives_502(settings: Settings, example_payload: dict[str, Any]) -> None:
    class FailingClient:
        def create_draft(self, draft: InvoiceDraft) -> str:
            raise InvoicingError("e-conomic er nede")

    client = create_app(settings, FailingClient()).test_client()
    client.post("/projects", json=example_payload, headers=KEY)
    rate = client.get("/installments?month=2026-11", headers=KEY).get_json()[0]
    response = client.post(f"/installments/{rate['id']}/invoice", headers=KEY)
    assert response.status_code == 502


def test_login(client: FlaskClient, settings: Settings) -> None:
    ProjectRepository(settings.database_path).add_user("deb", generate_password_hash("hemmelig1"))
    ok = client.post("/auth/login", json={"username": "deb", "password": "hemmelig1"}, headers=KEY)
    assert ok.status_code == 200
    wrong = client.post("/auth/login", json={"username": "deb", "password": "forkert"}, headers=KEY)
    assert wrong.status_code == 401
