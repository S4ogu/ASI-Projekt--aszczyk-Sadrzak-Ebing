"""Warstwa persistance z trybem sql oraz disabled, gdzie:
- sql jest trybem zapisującym każdą predykcję
- disabled jest trybem, w którym preddykcja działą noramlnie, ale nie jest zapisywana w bazie danych.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import JSON, DateTime, Float, Integer, String, create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    label: Mapped[int] = mapped_column(Integer)
    probability: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(tz=UTC)
    )


class PredictionRepository(Protocol):
    mode: str

    def save_prediction(
        self, *, payload: dict[str, Any], label: int, probability: float, model_version: str
    ) -> None: ...
    def close(self) -> None: ...


class DisabledPredictionRepository:
    mode = "disabled"

    def save_prediction(
        self, *, payload: dict[str, Any], label: int, probability: float, model_version: str
    ) -> None:
        return None

    def close(self) -> None:
        return None


class SQLPredictionRepository:
    """Zapis predykcji do bazy danych SQL"""

    mode = "sql"

    def __init__(self, db_url: str) -> None:
        url = make_url(db_url)
        connect_args: dict[str, Any] = {}
        if url.get_backend_name() == "sqlite":
            connect_args["check_same_thread"] = False
            if url.database and url.database != ":memory:":
                Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(db_url, connect_args=connect_args)
        Base.metadata.create_all(self.engine)
        self._session = sessionmaker(self.engine, expire_on_commit=False)

    def save_prediction(
        self, *, payload: dict[str, Any], label: int, probability: float, model_version: str
    ) -> None:
        with self._session.begin() as session:
            session.add(
                Prediction(
                    payload=payload,
                    label=label,
                    probability=probability,
                    model_version=model_version,
                )
            )

    def count_predictions(self) -> int:
        with self._session() as session:
            return session.scalar(select(func.count()).select_from(Prediction)) or 0

    def close(self) -> None:
        self.engine.dispose()


def build_prediction_repository(settings) -> PredictionRepository:
    if settings.persistence == "sql":
        return SQLPredictionRepository(settings.database_url)
    return DisabledPredictionRepository()
