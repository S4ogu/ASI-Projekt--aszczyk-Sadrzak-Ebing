import json
import logging
import sys
from datetime import UTC, datetime

PREDICTION_LOGGER_NAME = "asi_project.api.prediction_logger"


def get_prediction_logger() -> logging.Logger:
    logger = logging.getLogger(PREDICTION_LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler):
                handler.stream = sys.stdout

    return logger


def log_prediction(
    *, model_version: str, label: int, probability: float, persistence: str, t_pred: float
) -> None:
    record = {
        "timestamp": datetime.now(tz=UTC).isoformat(),
        "event": "prediction",
        "model_version": model_version,
        "label": label,
        "probability": probability,
        "persistence": persistence,
        "latency": round(t_pred, 4),
    }
    get_prediction_logger().info(json.dumps(record, ensure_ascii=False))
