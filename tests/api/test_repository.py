import pytest

pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient
from sqlalchemy import select

from asi_project.api.main import create_app
from asi_project.api.repository import (
    DisabledPredictionRepository,
    Prediction,
    SQLPredictionRepository,
)


def _sqlite_url(tmp_path):
    return f"sqlite:///{(tmp_path / 'predictions.db').as_posix()}"


def test_sql_repository_stores_record(tmp_path):
    repo = SQLPredictionRepository(_sqlite_url(tmp_path))
    repo.save_prediction(payload={"Month": "Nov"}, label=1, probability=0.9, model_version="v1")
    with repo._session() as session:
        record = session.scalars(select(Prediction)).one()
    assert record.payload == {"Month": "Nov"}
    assert (record.label, record.probability, record.model_version) == (1, 0.9, "v1")
    assert record.created_at is not None
    repo.close()


def test_predict_in_sql_mode_saves_prediction(tmp_path, settings, fake_model, auth, valid_payload):
    sql_settings = settings.model_copy(
        update={"persistence": "sql", "database_url": _sqlite_url(tmp_path)}
    )
    with TestClient(create_app(settings=sql_settings, model_package=fake_model)) as client:
        assert client.get("/healthz").json()["persistence"] == "sql"
        assert client.post("/predict", json=valid_payload, headers=auth).status_code == 200
        assert client.app.state.repository.count_predictions() == 1


def test_disabled_mode_predicts_without_saving(tmp_path, settings, fake_model, auth, valid_payload):
    disabled = settings.model_copy(update={"database_url": _sqlite_url(tmp_path)})
    with TestClient(create_app(settings=disabled, model_package=fake_model)) as client:
        assert isinstance(client.app.state.repository, DisabledPredictionRepository)
        assert client.post("/predict", json=valid_payload, headers=auth).status_code == 200
    assert not (tmp_path / "predictions.db").exists()
