"""Tests for TriageAgent bounded tool loop, path sandboxing, and FastAPI server."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from triage_agent.agent import SafeWorkspaceTools, run_triage_agent
from triage_agent.server import create_app

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_workspace_sandboxing_blocks_escape() -> None:
    tools = SafeWorkspaceTools(PROJECT_ROOT / "scenarios" / "empty_cart_crash")
    with pytest.raises(PermissionError):
        tools.read_file_lines("../../README.md", 1, 5)


def test_agent_diagnoses_both_scenarios_within_budget() -> None:
    r1 = run_triage_agent(PROJECT_ROOT / "scenarios" / "empty_cart_crash", max_steps=8)
    assert r1["status"] == "diagnosed"
    assert r1["steps_taken"] <= 8
    assert "ZeroDivisionError" in "\n".join(s["output_excerpt"] for s in r1["steps"])
    assert "app.py" in (r1["suspect_location"] or "")

    r2 = run_triage_agent(PROJECT_ROOT / "scenarios" / "tier_boundary_bug", max_steps=8)
    assert r2["status"] == "diagnosed"
    assert "billing.py" in (r2["suspect_location"] or "")


def test_api_endpoints() -> None:
    client = TestClient(create_app())
    assert client.get("/").status_code == 200
    sc = client.get("/api/scenarios").json()["scenarios"]
    assert len(sc) == 2
    res = client.post("/api/run", json={"scenario_id": sc[0]["id"], "max_steps": 8})
    assert res.status_code == 200
    assert res.json()["status"] == "diagnosed"
