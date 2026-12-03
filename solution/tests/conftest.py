import json
import sys
from pathlib import Path

import pytest

SOLUTION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOLUTION))

from uc10.config import REPO_ROOT, get_settings  # noqa: E402
from uc10.models import AIResult  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLES = REPO_ROOT / "context-data" / "sample-inputs"


def ai_from_signals(signals: dict, confidence: float = 0.9) -> AIResult:
    return AIResult(ok=True, provider="stub", model="recorded-signals", prompt_version="test",
                    classifier_label=signals.get("primary_topic"), confidence=confidence,
                    **{k: v for k, v in signals.items()})


@pytest.fixture(scope="session")
def signals() -> dict:
    data = json.loads((FIXTURES / "ai_signals.json").read_text(encoding="utf-8"))
    data.pop("_comment")
    return data


@pytest.fixture(scope="session")
def settings():
    return get_settings()


@pytest.fixture(scope="session")
def expected() -> dict:
    import csv
    path = REPO_ROOT / "evaluation" / "expected_routing.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["email"]: row for row in csv.DictReader(handle)}
