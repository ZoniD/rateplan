"""Fakturering: én fælles Protocol, to implementeringer (mock og e-conomic)."""

import itertools
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

import httpx

from rateplan.config import Settings

ECONOMIC_BASE_URL = "https://restapi.e-conomic.com"


class InvoicingError(Exception):
    """Fakturakladden kunne ikke oprettes."""


@dataclass(frozen=True)
class InvoiceDraft:
    customer_number: int
    customer_name: str
    invoice_date: date
    description: str
    amount: Decimal


class InvoiceClient(Protocol):
    def create_draft(self, draft: InvoiceDraft) -> str:
        """Opret en fakturakladde og returnér kladdens nummer."""
        ...


class MockInvoiceClient:
    """Bruges i udvikling, test og demo. Sender intet ud af huset."""

    def __init__(self) -> None:
        self._numbers = itertools.count(1)
        self.created: list[InvoiceDraft] = []

    def create_draft(self, draft: InvoiceDraft) -> str:
        self.created.append(draft)
        return f"MOCK-{next(self._numbers)}"


class EconomicInvoiceClient:
    """Opretter fakturakladder i e-conomic via deres REST-API."""

    def __init__(
        self,
        app_secret_token: str,
        agreement_grant_token: str,
        layout_number: int,
        payment_terms_number: int,
        vat_zone_number: int,
        product_number: str,
        base_url: str = ECONOMIC_BASE_URL,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url,
            headers={
                "X-AppSecretToken": app_secret_token,
                "X-AgreementGrantToken": agreement_grant_token,
            },
            timeout=timeout,
            transport=transport,
        )
        self.layout_number = layout_number
        self.payment_terms_number = payment_terms_number
        self.vat_zone_number = vat_zone_number
        self.product_number = product_number

    def _payload(self, draft: InvoiceDraft) -> dict[str, object]:
        return {
            "date": draft.invoice_date.isoformat(),
            "currency": "DKK",
            "customer": {"customerNumber": draft.customer_number},
            "layout": {"layoutNumber": self.layout_number},
            "paymentTerms": {"paymentTermsNumber": self.payment_terms_number},
            "recipient": {
                "name": draft.customer_name,
                "vatZone": {"vatZoneNumber": self.vat_zone_number},
            },
            "lines": [
                {
                    "description": draft.description,
                    "quantity": 1,
                    "unitNetPrice": float(draft.amount),
                    "product": {"productNumber": self.product_number},
                }
            ],
        }

    def create_draft(self, draft: InvoiceDraft) -> str:
        try:
            response = self._client.post("/invoices/drafts", json=self._payload(draft))
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise InvoicingError(
                f"e-conomic afviste fakturaen (HTTP {error.response.status_code})"
            ) from error
        except httpx.RequestError as error:
            raise InvoicingError("Kunne ikke kontakte e-conomic. Prøv igen senere.") from error
        return str(response.json()["draftInvoiceNumber"])


def build_invoice_client(settings: Settings) -> InvoiceClient:
    if settings.economic_mode == "live":
        return EconomicInvoiceClient(
            app_secret_token=settings.economic_app_secret_token,
            agreement_grant_token=settings.economic_agreement_grant_token,
            layout_number=settings.economic_layout_number,
            payment_terms_number=settings.economic_payment_terms_number,
            vat_zone_number=settings.economic_vat_zone_number,
            product_number=settings.economic_product_number,
        )
    return MockInvoiceClient()
