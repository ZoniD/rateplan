import json
from datetime import date
from decimal import Decimal

import httpx
import pytest

from rateplan.invoicing import EconomicInvoiceClient, InvoiceDraft, InvoicingError

DRAFT = InvoiceDraft(
    customer_number=1001,
    customer_name="Boligselskabet Eksempel",
    invoice_date=date(2027, 3, 1),
    description="Eksempelbyggeriet – rate 5",
    amount=Decimal("137481.25"),
)


def make_client(handler) -> EconomicInvoiceClient:
    return EconomicInvoiceClient(
        app_secret_token="secret",
        agreement_grant_token="grant",
        layout_number=19,
        payment_terms_number=1,
        vat_zone_number=1,
        product_number="100",
        transport=httpx.MockTransport(handler),
    )


def test_creates_draft_with_correct_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/invoices/drafts"
        assert request.headers["X-AppSecretToken"] == "secret"
        body = json.loads(request.content)
        assert body["customer"] == {"customerNumber": 1001}
        assert body["lines"][0]["unitNetPrice"] == 137481.25
        return httpx.Response(201, json={"draftInvoiceNumber": 42})

    assert make_client(handler).create_draft(DRAFT) == "42"


def test_http_error_becomes_invoicing_error() -> None:
    client = make_client(lambda request: httpx.Response(401, json={"message": "nope"}))
    with pytest.raises(InvoicingError, match="HTTP 401"):
        client.create_draft(DRAFT)


def test_network_error_becomes_invoicing_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=request)

    with pytest.raises(InvoicingError, match="Kunne ikke kontakte"):
        make_client(handler).create_draft(DRAFT)
