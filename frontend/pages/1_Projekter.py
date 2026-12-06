"""Projektoversigt og oprettelse af nye projekter."""

from datetime import date

import pandas as pd
import streamlit as st
from common import get_client, installment_rows, require_login

from rateplan.api_client import ApiError
from rateplan.forms import FormError, build_project_payload
from rateplan.money import format_kr

st.set_page_config(page_title="Projekter – Rateplan", layout="wide")
require_login()
client = get_client()

st.title("Projekter")

try:
    projects = client.list_projects()
except ApiError as error:
    st.error(str(error))
    st.stop()

if projects:
    st.dataframe(
        [
            {
                "Id": p["id"],
                "Projekt": p["name"],
                "Kunde": p["customer_name"],
                "Honorar": format_kr(p["total_fee"]),
                "Rater": p["installment_count"],
                "Faktureret": p["invoiced_count"],
            }
            for p in projects
        ],
        hide_index=True,
    )
else:
    st.info("Der er ingen projekter endnu. Opret det første herunder.")

st.header("Opret nyt projekt")

with st.form("new_project"):
    col1, col2, col3 = st.columns([2, 2, 1])
    name = col1.text_input("Projektnavn")
    customer_name = col2.text_input("Kunde")
    customer_number = col3.number_input("Kundenr. i e-conomic", min_value=1, step=1)

    st.subheader("Faser")
    st.caption("Ratemønster: vægte pr. måned. '1,1,1' = tre lige store rater, '2,1' = 2/3 + 1/3.")
    phases = st.data_editor(
        pd.DataFrame(
            [{"Fase": "", "Honorar": None, "Startmåned": date.today(), "Ratemønster": "1"}]
        ),
        num_rows="dynamic",
        column_config={
            "Honorar": st.column_config.NumberColumn(min_value=0, format="%.2f"),
            "Startmåned": st.column_config.DateColumn(format="MM/YYYY"),
        },
        key="phases",
    )

    st.subheader("Fordelingsydelser (valgfri)")
    st.caption("Faser: kommasepareret liste over de faser, ydelsen fordeles forholdsmæssigt på.")
    distribution = st.data_editor(
        pd.DataFrame(columns=["Ydelse", "Beløb", "Faser"]).astype(
            {"Ydelse": str, "Beløb": float, "Faser": str}
        ),
        num_rows="dynamic",
        key="distribution",
    )

    st.subheader("Underrådgivere (valgfri)")
    st.caption("Faste beløb skrives som 'Projektforslag=154000; Udførelse=176000'.")
    subs = st.data_editor(
        pd.DataFrame(
            columns=["Underrådgiver", "Type", "Samlet beløb", "Faste beløb pr. fase"]
        ).astype(
            {"Underrådgiver": str, "Type": str, "Samlet beløb": float, "Faste beløb pr. fase": str}
        ),
        num_rows="dynamic",
        column_config={
            "Type": st.column_config.SelectboxColumn(options=["Procent", "Faste beløb"]),
        },
        key="subs",
    )

    preview_clicked = st.form_submit_button("Beregn forhåndsvisning")
    save_clicked = st.form_submit_button("Gem projekt", type="primary")

if preview_clicked or save_clicked:
    try:
        payload = build_project_payload(
            name,
            customer_name,
            int(customer_number),
            phases.to_dict("records"),
            distribution.to_dict("records"),
            subs.to_dict("records"),
        )
        if save_clicked:
            project = client.create_project(payload)
            st.success(f"Projektet '{project['name']}' er oprettet med id {project['id']}.")
        else:
            plan = client.preview_project(payload)
            st.metric("Samlet honorar", format_kr(plan["total_fee"]))
            st.dataframe(installment_rows(plan["installments"]), hide_index=True)
    except (FormError, ApiError) as error:
        st.error(str(error))
