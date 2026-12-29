# AGENTRA 2K26 — Slides & 3-Min Video Outline

- **Event:** [AGENTRA 2K26](https://agentra-2k26.devpost.com/) (Closes Feb 12, 2027)
- **Deliverables:** Repo + 2–5 min video + slides

## 5-Slide Deck Outline
1. **Problem:** Developers waste time manually jumping from CI test failures to tracebacks, source lines, and caller search.
2. **Agent Architecture:** Bounded 5-phase tool loop (`PLAN_AND_DISCOVER -> OBSERVE_FAILURE -> INSPECT_SOURCE -> IMPACT_RADIUS -> SYNTHESIZE_VERDICT`) with path sandboxing and cycle/step-budget guards.
3. **Live Demo:** Run TriageAgent on two broken repos and inspect every step's tool call and output.
4. **Safety & Guardrails:** Path-traversal prevention (`PermissionError`), zero duplicate read calls, max-step cap.
5. **Next Steps:** GitHub PR webhook integration & automated patch verification re-run.
