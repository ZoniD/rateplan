import pytest

from rateplan.config import Settings


def test_empty_economic_numbers_count_as_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    # Som når .env.example er kopieret til .env uden at udfylde e-conomic-felterne
    monkeypatch.setenv("API_KEY", "test-key")
    monkeypatch.setenv("ECONOMIC_MODE", "mock")
    monkeypatch.setenv("ECONOMIC_LAYOUT_NUMBER", "")
    monkeypatch.setenv("ECONOMIC_PAYMENT_TERMS_NUMBER", "")
    monkeypatch.setenv("ECONOMIC_VAT_ZONE_NUMBER", "")

    settings = Settings.from_env()

    assert settings.economic_layout_number == 0
    assert settings.economic_payment_terms_number == 0
    assert settings.economic_vat_zone_number == 0
