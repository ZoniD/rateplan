"""Fælles hjælpefunktioner til alle Streamlit-sider."""

from typing import Any

import streamlit as st

from rateplan.api_client import RateplanApiClient
from rateplan.money import format_kr


@st.cache_resource
def get_client() -> RateplanApiClient:
    """Én klient pr. server-proces – genbruges på tværs af reruns."""
    return RateplanApiClient.from_env()


def require_login() -> None:
    """Stop siden her, hvis brugeren ikke er logget ind."""
    if "username" not in st.session_state:
        st.warning("Du skal logge ind på forsiden først.")
        st.page_link("app.py", label="Gå til login")
        st.stop()


def installment_rows(installments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """API-rater -> rækker, der er pæne at vise i st.dataframe."""
    return [
        {
            "Rate": i["number"],
            "Projekt": i.get("project_name") or "",
            "Fase": i["phase_name"],
            "Måned": i["month"][:7],
            "Beløb": format_kr(i["amount"]),
            "Egen andel": format_kr(i["own_share"]),
            "Status": "Faktureret" if i["status"] == "invoiced" else "Planlagt",
            "Fakturanr.": i.get("invoice_number") or "",
        }
        for i in installments
    ]
