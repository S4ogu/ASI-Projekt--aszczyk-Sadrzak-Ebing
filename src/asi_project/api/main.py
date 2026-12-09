"""Usługa predykcji FastAPI: ``GET /healthz`` i ``POST /predict``.

Uruchomienie lokalne (środowisko asi-ml, plik .env w katalogu głównym repo):

    uvicorn asi_project.api.main:create_app --factory --port 8000
"""

import time
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import Depends, FastAPI, Request

from asi_project.api.logging_utils import log_prediction
from asi_project.api.repository import PredictionRepository, build_prediction_repository
from asi_project.api.schemas import HealthResponse, PredictRequest, PredictResponse
from asi_project.api.security import require_api_key
from asi_project.api.settings import Settings, get_settings
from asi_project.data import normalize_input
from asi_project.model_package import load_model_package


def create_app(
    settings: Settings | None = None,
    model_package=None,
    repository: PredictionRepository | None = None,
) -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings or get_settings()
        # Model wczytywany raz przy starcie — ta sama funkcja co w scripts/smoke_test.py.
        app.state.model = model_package or load_model_package(app.state.settings.model_path)
        app.state.repository = repository or build_prediction_repository(app.state.settings)
        yield
        app.state.repository.close()

    app = FastAPI(title="ASI - online shoppers predict API", lifespan=lifespan)

    @app.get("/healthz", response_model=HealthResponse)
    def healthz(request: Request) -> HealthResponse:
        return HealthResponse(
            status="ok",
            model_version=request.app.state.model.version(),
            persistence=request.app.state.settings.persistence,
        )

    @app.post(
        "/predict",
        response_model=PredictResponse,
        dependencies=[Depends(require_api_key)],
    )
    def predict(payload: PredictRequest, request: Request) -> PredictResponse:
        start = time.perf_counter()
        model = request.app.state.model
        # input normalization (model preprocessing zostaje wewnątrz zapisanego modelu)
        frame = normalize_input(pd.DataFrame([payload.model_dump()]))
        label = int(model.predict(frame).iloc[0])
        probability = float(model.predict_proba(frame).iloc[0])

        response = PredictResponse(
            label=label, probability=probability, model_version=model.version()
        )
        request.app.state.repository.save_prediction(
            payload=payload.model_dump(mode="json"),
            label=response.label,
            probability=response.probability,
            model_version=response.model_version,
        )
        t_pred = (time.perf_counter() - start) * 1000
        log_prediction(
            model_version=response.model_version,
            label=response.label,
            probability=response.probability,
            persistence=request.app.state.settings.persistence,
            t_pred=t_pred,
        )
        return response

    return app
