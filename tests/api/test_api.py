"""Testy API (kroki 1-7 Sprintu 4): /healthz, kontrakt /predict, walidacja 422 i API_KEY 401."""

import json

import pytest
from pydantic import ValidationError

from asi_project.api.schemas import PredictRequest
from asi_project.api.settings import Settings
from asi_project.config import get_contract, load_project_config


# /healthz
def test_healthz_without_token(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "model_version": "fake@0000000",
        "persistence": "disabled",
    }


# /predict: poprawny request
def test_predict_valid_request(client, auth, valid_payload):
    response = client.post("/predict", json=valid_payload, headers=auth)
    assert response.status_code == 200
    assert response.json() == {"label": 1, "probability": 0.87, "model_version": "fake@0000000"}


def test_predict_applies_input_normalization(client, auth, valid_payload, fake_model):
    client.post("/predict", json=valid_payload, headers=auth)
    frame = fake_model.seen_frames[-1]
    assert list(frame.columns) == list(PredictRequest.model_fields)
    # normalize_input zamienia kody kategorii na typ category
    assert str(frame["Browser"].dtype) == "category"


def test_model_is_loaded_once(settings, auth, valid_payload, monkeypatch, fake_model):
    from fastapi.testclient import TestClient

    from asi_project.api import main

    calls = []

    def fake_loader(path):
        calls.append(path)
        return fake_model

    monkeypatch.setattr(main, "load_model_package", fake_loader)
    with TestClient(main.create_app(settings=settings)) as test_client:
        for _ in range(3):
            assert test_client.post("/predict", json=valid_payload, headers=auth).status_code == 200
    assert calls == [settings.model_path]


# /predict: walidacja
@pytest.mark.parametrize(
    "change",
    [
        {"Month": "Foo"},
        {"Administrative": "many"},
        {"BounceRates": 1.5},
        {"Browser": 99},
        {"VisitorType": "Robot"},
        {"PageValues": 0.0},  # EXCLUDED FEATURE - nie jest częścią kontraktu
    ],
)
def test_predict_invalid_payload_returns_422(client, auth, valid_payload, change):
    response = client.post("/predict", json={**valid_payload, **change}, headers=auth)
    assert response.status_code == 422


def test_predict_missing_field_returns_422(client, auth, valid_payload):
    valid_payload.pop("Month")
    response = client.post("/predict", json=valid_payload, headers=auth)
    assert response.status_code == 422


# /predict: API_KEY 401
def test_predict_without_token_returns_401(client, valid_payload, fake_model):
    response = client.post("/predict", json=valid_payload)
    assert response.status_code == 401
    assert fake_model.seen_frames == []


def test_predict_with_wrong_token_returns_401(client, valid_payload, fake_model):
    response = client.post("/predict", json=valid_payload, headers={"X-API-Key": "wrong"})
    assert response.status_code == 401
    assert fake_model.seen_frames == []


# kontrakt i konfiguracja
def test_schema_matches_project_features():
    config = load_project_config()
    contract = get_contract(config)
    fields = set(PredictRequest.model_fields)
    assert fields == set(config.model_features)
    assert not fields & set(contract.excluded_features)


def test_settings_require_api_key(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_read_from_env(monkeypatch):
    monkeypatch.setenv("API_KEY", "from-env")
    monkeypatch.setenv("PERSISTENCE", "sql")
    settings = Settings(_env_file=None)
    assert settings.api_key.get_secret_value() == "from-env"
    assert settings.persistence == "sql"
    assert "from-env" not in repr(settings)


def test_predict_emits_json_log(client, auth, valid_payload, capsys):
    response = client.post("/predict", json=valid_payload, headers=auth)
    assert response.status_code == 200

    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert len(lines) == 1
    log_record = json.loads(lines[0])
    assert log_record["event"] == "prediction"
    assert log_record["model_version"] == "fake@0000000"
    assert log_record["label"] == 1
    assert log_record["probability"] == 0.87
    assert log_record["persistence"] == "disabled"
    assert isinstance(log_record["latency"], (int, float))
    assert auth["X-API-Key"] not in lines[0]


def test_failed_predict_does_not_emit_log(client, valid_payload, capsys):
    response = client.post("/predict", json=valid_payload)  # brak tokena
    assert response.status_code == 401
    assert capsys.readouterr().out.strip() == ""
