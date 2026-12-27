from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from gpucost.engine import MAX_REQUESTS, PRICES, SHAPES, Workload, estimate

WEB = Path(__file__).parent.parent / "web"
web = FastAPI(title="GPU cost calculator")


class Inputs(BaseModel):
    gpu: Literal[tuple(PRICES["modal"]["gpus"])] = "A10"
    requests_per_day: float = Field(5000, ge=1, le=MAX_REQUESTS)
    seconds_per_request: float = Field(2, ge=0.05, le=3600)
    concurrency: int = Field(1, ge=1, le=100)
    shape: Literal[tuple(SHAPES)] = "business"
    cold_start: float = Field(20, ge=0, le=600)
    idle_window: float = Field(60, ge=2, le=3600)
    cpu_cores: float = Field(2, ge=0.125, le=64)
    memory_gib: float = Field(16, ge=0.125, le=336)
    max_wait: float = Field(10, ge=0, le=3600)


@web.get("/")
def home():
    return FileResponse(WEB / "index.html")


@web.get("/api/options")
def options():
    return {"gpus": {k: g["name"] for k, g in PRICES["modal"]["gpus"].items()}, "checked": PRICES["checked"]}


@web.post("/api/estimate")
def run(inputs: Inputs):
    return estimate(Workload(**inputs.model_dump()))
