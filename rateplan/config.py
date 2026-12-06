"""Konfiguration fra environment variables (.env)."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv


class ConfigError(Exception):
    """En nødvendig indstilling mangler eller er ugyldig."""


@dataclass(frozen=True)
class Settings:
    api_key: str
    database_path: Path
    host: str
    port: int
    economic_mode: Literal["mock", "live"]
    economic_app_secret_token: str = ""
    economic_agreement_grant_token: str = ""
    economic_layout_number: int = 0
    economic_payment_terms_number: int = 0
    economic_vat_zone_number: int = 0
    economic_product_number: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        api_key = os.environ.get("API_KEY", "")
        if not api_key:
            raise ConfigError("API_KEY mangler. Kopiér .env.example til .env og udfyld den.")

        mode = os.environ.get("ECONOMIC_MODE", "mock")
        if mode not in ("mock", "live"):
            raise ConfigError("ECONOMIC_MODE skal være 'mock' eller 'live'")

        settings = cls(
            api_key=api_key,
            database_path=Path(os.environ.get("DATABASE_PATH", "data/rateplan.db")),
            host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", "5000")),
            economic_mode=mode,
            economic_app_secret_token=os.environ.get("ECONOMIC_APP_SECRET_TOKEN", ""),
            economic_agreement_grant_token=os.environ.get("ECONOMIC_AGREEMENT_GRANT_TOKEN", ""),
            economic_layout_number=int(os.environ.get("ECONOMIC_LAYOUT_NUMBER") or "0"),
            economic_payment_terms_number=int(
                os.environ.get("ECONOMIC_PAYMENT_TERMS_NUMBER") or "0"
            ),
            economic_vat_zone_number=int(os.environ.get("ECONOMIC_VAT_ZONE_NUMBER") or "0"),
            economic_product_number=os.environ.get("ECONOMIC_PRODUCT_NUMBER", ""),
        )
        if mode == "live" and not (
            settings.economic_app_secret_token and settings.economic_agreement_grant_token
        ):
            raise ConfigError("ECONOMIC_MODE=live kræver begge e-conomic-tokens i .env")
        return settings
