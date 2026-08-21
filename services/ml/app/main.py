from datetime import datetime, timezone

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .predictor import Predictor

app = FastAPI(title="ClimaSense ML Service", version="0.1.0")
predictor = Predictor()


class PredictRequest(BaseModel):
    latest: dict[str, float | None]
    sequence: list[dict[str, float | None]] = Field(default_factory=list)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model_version": predictor.version}


@app.post("/predict")
def predict(request: PredictRequest) -> dict:
    result = predictor.predict(request.latest, request.sequence)
    return {"generated_at": datetime.now(timezone.utc).isoformat(), **result}

