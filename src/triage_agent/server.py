"""FastAPI server for TriageAgent (AGENTRA 2K26)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from triage_agent.agent import run_triage_agent

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS_DIR = PROJECT_ROOT / "scenarios"
WEB_DIR = PROJECT_ROOT / "web"

SCENARIO_META = [
    {
        "id": "empty_cart_crash",
        "title": "Scenario 1: Empty Cart Division Crash",
        "issue": "Checkout throws ZeroDivisionError when cart has 0 items.",
    },
    {
        "id": "tier_boundary_bug",
        "title": "Scenario 2: Free-Shipping Threshold Regression",
        "issue": "Orders of exact ₹500 are still charged ₹49 shipping.",
    },
]


class RunRequest(BaseModel):
    scenario_id: str = Field(..., min_length=1)
    max_steps: int = Field(8, ge=2, le=12)


def create_app() -> FastAPI:
    app = FastAPI(title="TriageAgent — Autonomous Repo Bug Triage", version="0.1.0")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/scenarios")
    def list_scenarios() -> dict:
        return {"scenarios": SCENARIO_META}

    @app.post("/api/run")
    def run(req: RunRequest) -> dict:
        meta = next((s for s in SCENARIO_META if s["id"] == req.scenario_id), None)
        if meta is None:
            raise HTTPException(status_code=404, detail="Unknown scenario ID.")
        target = SCENARIOS_DIR / req.scenario_id
        return run_triage_agent(target, issue_description=meta["issue"], max_steps=req.max_steps)

    return app


app = create_app()
