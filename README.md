# TriageAgent — AGENTRA 2K26

Bounded multi-step engineering triage agent: inspects workspace layout, executes `pytest`, parses failure tracebacks, reads suspect source and assertion lines inside a sandboxed directory, traces symbol impact, and produces a grounded fix proposal.

## Quick Start

```bash
cd /home/charizard/hackathons/agentra-2k26-repo-triage
pip install -r requirements.txt
PYTHONPATH=src pytest -v
PYTHONPATH=src uvicorn triage_agent.server:app --host 127.0.0.1 --port 8007
```

Open **http://127.0.0.1:8007**.
