"""Atrapa modelu i ustawienia wstrzykiwane bez .env i bez prawdziwej bazy."""

import pandas as pd
import pytest

pytest.importorskip("fastapi", reason="Zainstaluj zależności API: requirements/api.txt")

from fastapi.testclient import TestClient

from asi_project.api.main import create_app
from asi_project.api.settings import Settings

TEST_API_KEY = "test-key"


class FakeModelPackage:
    """Atrapa ModelPackage: zapamiętuje ramki, które dostał, i zwraca stały wynik."""

    def __init__(self, label: int = 1, probability: float = 0.87):
        self.label = label
        self.probability = probability
        self.seen_frames: list[pd.DataFrame] = []

    def predict(self, frame: pd.DataFrame) -> pd.Series:
        self.seen_frames.append(frame)
        return pd.Series([self.label] * len(frame), index=frame.index)

    def predict_proba(self, frame: pd.DataFrame) -> pd.Series:
        return pd.Series([self.probability] * len(frame), index=frame.index)

    def version(self) -> str:
        return "fake@0000000"


@pytest.fixture
def fake_model() -> FakeModelPackage:
    return FakeModelPackage()


@pytest.fixture
def settings() -> Settings:
    return Settings(api_key=TEST_API_KEY, persistence="disabled", _env_file=None)


@pytest.fixture
def client(settings, fake_model):
    with TestClient(create_app(settings=settings, model_package=fake_model)) as test_client:
        yield test_client


@pytest.fixture
def auth() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}


@pytest.fixture
def valid_payload() -> dict:
    return {
        "Administrative": 2,
        "Administrative_Duration": 64.0,
        "Informational": 0,
        "Informational_Duration": 0.0,
        "ProductRelated": 30,
        "ProductRelated_Duration": 1200.5,
        "BounceRates": 0.01,
        "ExitRates": 0.03,
        "SpecialDay": 0.0,
        "Month": "Nov",
        "OperatingSystems": 2,
        "Browser": 2,
        "Region": 1,
        "TrafficType": 2,
        "VisitorType": "Returning_Visitor",
        "Weekend": False,
    }
