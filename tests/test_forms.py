from datetime import date

import pytest

from rateplan.forms import FormError, build_project_payload, parse_fixed_amounts, parse_weights
from rateplan.schemas import ProjectIn


def test_parse_weights() -> None:
    assert parse_weights("1, 2,2", "Fase") == [1, 2, 2]


def test_parse_weights_rejects_text() -> None:
    with pytest.raises(FormError):
        parse_weights("en,to", "Fase")


def test_parse_fixed_amounts() -> None:
    assert parse_fixed_amounts("A=100; B=2,5", "Sub") == {"A": "100.00", "B": "2.50"}


def test_payload_is_valid_for_api() -> None:
    payload = build_project_payload(
        "Projekt",
        "Kunde",
        1,
        phases=[
            {"Fase": "A", "Honorar": 1000.0, "Startmåned": date(2027, 1, 15), "Ratemønster": "1,1"},
            {"Fase": None, "Honorar": None, "Startmåned": None, "Ratemønster": None},
        ],
        distribution=[{"Ydelse": "PL", "Beløb": 100.0, "Faser": "A"}],
        subs=[{"Underrådgiver": "S", "Type": "Procent", "Samlet beløb": 50.0}],
    )
    project = ProjectIn.model_validate(payload)
    assert len(project.phases) == 1
    assert project.phases[0].start_month == date(2027, 1, 1)
