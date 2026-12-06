"""Hvad skal faktureres i en given måned – og opret kladder i e-conomic."""

from datetime import date

import streamlit as st
from common import get_client, require_login

from rateplan.api_client import ApiError
from rateplan.money import format_kr

st.set_page_config(page_title="Fakturering – Rateplan", layout="wide")
require_login()
client = get_client()

st.title("Faktureres denne måned")

chosen = st.date_input("Måned", value=date.today(), format="DD/MM/YYYY")
month = chosen.strftime("%Y-%m") if isinstance(chosen, date) else date.today().strftime("%Y-%m")

try:
    installments = client.installments_for_month(month)
except ApiError as error:
    st.error(str(error))
    st.stop()

if not installments:
    st.info(f"Ingen rater i {month}.")
    st.stop()

for i in installments:
    col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
    col1.write(f"**{i['project_name']}** – rate {i['number']} ({i['phase_name']})")
    col2.write(format_kr(i["amount"]))
    if i["status"] == "invoiced":
        col3.write("Faktureret")
        col4.write(f"Kladde {i['invoice_number']}")
    else:
        col3.write("Planlagt")
        if col4.button("Opret fakturakladde", key=f"invoice-{i['id']}"):
            try:
                result = client.invoice_installment(i["id"])
            except ApiError as error:
                st.error(str(error))
            else:
                st.success(f"Fakturakladde {result['invoice_number']} oprettet.")
                st.rerun()
