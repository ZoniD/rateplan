"""Forside: login. Start med: uv run streamlit run frontend/app.py"""

import streamlit as st
from common import get_client

from rateplan.api_client import ApiError

st.set_page_config(page_title="Rateplan")
st.title("Rateplan")

if "username" in st.session_state:
    st.success(f"Logget ind som **{st.session_state.username}**.")
    st.write("Vælg en side i menuen til venstre.")
    if st.button("Log ud"):
        del st.session_state["username"]
        st.rerun()
    st.stop()

with st.form("login"):
    username = st.text_input("Brugernavn")
    password = st.text_input("Kodeord", type="password")
    submitted = st.form_submit_button("Log ind")

if submitted:
    if not username or not password:
        st.error("Udfyld både brugernavn og kodeord.")
    else:
        try:
            user = get_client().login(username, password)
        except ApiError as error:
            st.error(str(error))
        else:
            st.session_state.username = user["username"]
            st.rerun()
