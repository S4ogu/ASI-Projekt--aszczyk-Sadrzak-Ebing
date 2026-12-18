import pytest
from scripts import smoke_api


def test_validate_health_accepts_expected_persistence():
    model_version, persistence = smoke_api.validate_health(
        {"status": "ok", "model_version": "model@abc1234", "persistence": "sql"},
        expected_persistence="sql",
    )

    assert model_version == "model@abc1234"
    assert persistence == "sql"


def test_validate_health_rejects_unexpected_persistence():
    with pytest.raises(RuntimeError, match="Expected persistence"):
        smoke_api.validate_health(
            {"status": "ok", "model_version": "model@abc1234", "persistence": "disabled"},
            expected_persistence="sql",
        )


def test_validate_prediction_accepts_contract():
    smoke_api.validate_prediction(
        {"label": 1, "probability": 0.87, "model_version": "model@abc1234"},
        expected_model_version="model@abc1234",
    )


@pytest.mark.parametrize(
    "prediction",
    [
        {"label": True, "probability": 0.87, "model_version": "model@abc1234"},
        {"label": 2, "probability": 0.87, "model_version": "model@abc1234"},
        {"label": 1, "probability": float("nan"), "model_version": "model@abc1234"},
        {"label": 1, "probability": 0.87, "model_version": "other@abc1234"},
    ],
)
def test_validate_prediction_rejects_invalid_contract(prediction):
    with pytest.raises(RuntimeError):
        smoke_api.validate_prediction(prediction, expected_model_version="model@abc1234")


def test_run_smoke_test_checks_sql_record_count(monkeypatch, capsys):
    responses = iter(
        [
            {"status": "ok", "model_version": "model@abc1234", "persistence": "sql"},
            {"label": 1, "probability": 0.87, "model_version": "model@abc1234"},
        ]
    )
    counts = iter([4, 5])
    monkeypatch.setattr(smoke_api, "request_json", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(smoke_api, "count_predictions", lambda database_url: next(counts))

    smoke_api.run_smoke_test(
        base_url="http://localhost:8080/",
        api_key="test-key",
        expected_persistence="sql",
        database_url="sqlite:///test.db",
    )

    assert "saved record (5)" in capsys.readouterr().out


def test_run_smoke_test_does_not_query_database_in_disabled_mode(monkeypatch, capsys):
    responses = iter(
        [
            {"status": "ok", "model_version": "model@abc1234", "persistence": "disabled"},
            {"label": 0, "probability": 0.13, "model_version": "model@abc1234"},
        ]
    )
    monkeypatch.setattr(smoke_api, "request_json", lambda *args, **kwargs: next(responses))

    def unexpected_database_query(database_url):
        raise AssertionError("disabled mode must not query a database")

    monkeypatch.setattr(smoke_api, "count_predictions", unexpected_database_query)
    smoke_api.run_smoke_test(
        base_url="http://localhost:8080",
        api_key="test-key",
        expected_persistence="disabled",
        database_url=None,
    )

    assert "persistence=disabled" in capsys.readouterr().out
