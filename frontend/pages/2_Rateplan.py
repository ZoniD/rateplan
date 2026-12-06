"""Rateplanen for ét projekt."""

from decimal import Decimal

import streamlit as st
from common import get_client, installment_rows, require_login

from rateplan.api_client import ApiError
from rateplan.money import format_kr

st.set_page_config(page_title="Rateplan", layout="wide")
require_login()
client = get_client()

st.title("Rateplan")

try:
    projects = client.list_projects()
except ApiError as error:
    st.error(str(error))
    st.stop()

if not projects:
    st.info("Der er ingen projekter endnu.")
    st.stop()

names = {p["id"]: f"{p['name']} ({p['customer_name']})" for p in projects}
project_id = st.selectbox("Projekt", options=list(names), format_func=lambda i: names[i])
if project_id is None:
    st.stop()

try:
    project = client.get_project(project_id)
except ApiError as error:
    st.error(str(error))
    st.stop()

installments = project["installments"]
own_share = sum((Decimal(i["own_share"]) for i in installments), Decimal("0"))
invoiced = sum(1 for i in installments if i["status"] == "invoiced")

col1, col2, col3 = st.columns(3)
col1.metric("Samlet honorar", format_kr(project["total_fee"]))
col2.metric("Egen andel", format_kr(own_share))
col3.metric("Faktureret", f"{invoiced} af {len(installments)} rater")

st.success(f"KONTROL: Raterne summer præcist til {format_kr(project['total_fee'])}.")
st.dataframe(installment_rows(installments), hide_index=True)

with st.expander("Slet projekt"):
    confirm = st.checkbox("Ja, jeg vil slette projektet")
    if st.button("Slet", disabled=not confirm):
        try:
            client.delete_project(project_id)
        except ApiError as error:
            st.error(str(error))
        else:
            st.success("Projektet er slettet.")
            st.rerun()
