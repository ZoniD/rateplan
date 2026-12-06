import json
from pathlib import Path
from typing import Any

import pytest

from rateplan.domain import ProjectDefinition
from rateplan.schemas import ProjectIn

EXAMPLE = Path(__file__).parent.parent / "examples" / "eksempelprojekt.json"


@pytest.fixture
def example_payload() -> dict[str, Any]:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


@pytest.fixture
def example_project(example_payload: dict[str, Any]) -> ProjectDefinition:
    return ProjectIn.model_validate(example_payload).to_domain()
