"""Omsætter tabel-input fra Streamlit til et JSON-payload for API'et.

Ren Python uden Streamlit-import, så det kan unit-testes.
"""

import math
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any


class FormError(ValueError):
    """Brugerens input i formularen kan ikke forstås."""


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and not value.strip()


def to_amount(value: Any, field: str) -> str:
    """Tal fra en tabelcelle -> beløbstekst, fx 950000.0 -> '950000.00'."""
    if _is_blank(value):
        raise FormError(f"{field}: mangler et beløb")
    try:
        amount = Decimal(str(value).replace(" ", "").replace(",", "."))
    except InvalidOperation as error:
        raise FormError(f"{field}: '{value}' er ikke et gyldigt beløb") from error
    return str(amount.quantize(Decimal("0.01")))


def parse_weights(text: Any, field: str) -> list[int]:
    """'1, 2, 2' -> [1, 2, 2]"""
    if _is_blank(text):
        raise FormError(f"{field}: angiv ratemønster, fx '1,1,1'")
    try:
        return [int(part) for part in str(text).split(",") if part.strip()]
    except ValueError as error:
        raise FormError(f"{field}: ratemønster skal være heltal adskilt af komma") from error


def parse_names(text: Any) -> list[str]:
    """'Projektforslag, Udbudsprojekt' -> ['Projektforslag', 'Udbudsprojekt']"""
    if _is_blank(text):
        return []
    return [part.strip() for part in str(text).split(",") if part.strip()]


def parse_fixed_amounts(text: Any, field: str) -> dict[str, str]:
    """'Projektforslag=154000; Udførelse=176000' -> {'Projektforslag': '154000.00', ...}"""
    result: dict[str, str] = {}
    if _is_blank(text):
        return result
    for part in str(text).split(";"):
        if not part.strip():
            continue
        if "=" not in part:
            raise FormError(f"{field}: skriv faste beløb som 'Fase=beløb; Fase=beløb'")
        name, amount = part.split("=", 1)
        result[name.strip()] = to_amount(amount, field)
    return result


def build_project_payload(
    name: str,
    customer_name: str,
    customer_number: int,
    phases: list[dict[str, Any]],
    distribution: list[dict[str, Any]],
    subs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Saml formularens felter og tabeller til det JSON, som POST /projects forventer."""
    payload_phases = []
    for row in phases:
        if _is_blank(row.get("Fase")):
            continue
        label = f"Fase '{row['Fase']}'"
        start = row.get("Startmåned")
        if not isinstance(start, date):
            raise FormError(f"{label}: vælg en startmåned")
        payload_phases.append(
            {
                "name": str(row["Fase"]).strip(),
                "fee": to_amount(row.get("Honorar"), label),
                "start_month": start.isoformat(),
                "weights": parse_weights(row.get("Ratemønster"), label),
            }
        )

    payload_distribution = []
    for row in distribution:
        if _is_blank(row.get("Ydelse")):
            continue
        label = f"Fordelingsydelse '{row['Ydelse']}'"
        payload_distribution.append(
            {
                "name": str(row["Ydelse"]).strip(),
                "amount": to_amount(row.get("Beløb"), label),
                "phase_names": parse_names(row.get("Faser")),
            }
        )

    payload_subs = []
    for row in subs:
        if _is_blank(row.get("Underrådgiver")):
            continue
        label = f"Underrådgiver '{row['Underrådgiver']}'"
        mode = "fixed" if row.get("Type") == "Faste beløb" else "percent"
        total = row.get("Samlet beløb")
        payload_subs.append(
            {
                "name": str(row["Underrådgiver"]).strip(),
                "mode": mode,
                "total": "0.00" if _is_blank(total) else to_amount(total, label),
                "fixed_amounts": parse_fixed_amounts(row.get("Faste beløb pr. fase"), label),
            }
        )

    return {
        "name": name.strip(),
        "customer_name": customer_name.strip(),
        "customer_number": customer_number,
        "phases": payload_phases,
        "distribution_items": payload_distribution,
        "sub_consultants": payload_subs,
    }
