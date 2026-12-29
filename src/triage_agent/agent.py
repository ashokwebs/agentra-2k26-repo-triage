"""Tool-using autonomous triage agent with step budget, cycle guard, and full trace."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

TRACE_FILE_LINE_RE = re.compile(r"([A-Za-z0-9_./-]+\.py):(\d+)")
FAILED_TEST_RE = re.compile(r"FAILED\s+([^\s]+)")


@dataclass(frozen=True)
class AgentStep:
    step: int
    phase: str
    tool: str
    args: dict[str, Any]
    observation_summary: str
    output_excerpt: str


class SafeWorkspaceTools:
    """Read-only + sandboxed test runner confined strictly inside workspace_root."""

    def __init__(self, workspace_root: Path) -> None:
        self.root = workspace_root.resolve()

    def _resolve_safe(self, rel_path: str) -> Path:
        candidate = (self.root / rel_path).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise PermissionError(f"Path escapes workspace: {rel_path}")
        return candidate

    def list_files(self) -> list[str]:
        files = []
        for p in sorted(self.root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts:
                files.append(str(p.relative_to(self.root)))
        return files

    def run_tests(self) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short"],
            cwd=str(self.root),
            capture_output=True,
            text=True,
            timeout=15,
        )
        combined = (proc.stdout + "\n" + proc.stderr).strip()
        return {
            "returncode": proc.returncode,
            "passed": proc.returncode == 0,
            "output": combined,
        }

    def read_file_lines(self, rel_path: str, start_line: int, end_line: int) -> str:
        target = self._resolve_safe(rel_path)
        lines = target.read_text(encoding="utf-8").splitlines()
        s = max(1, start_line)
        e = min(len(lines), end_line)
        return "\n".join(f"{i:4d} | {lines[i - 1]}" for i in range(s, e + 1))

    def search_code(self, symbol: str) -> list[dict[str, Any]]:
        hits: list[dict[str, Any]] = []
        for rel in self.list_files():
            if not rel.endswith(".py"):
                continue
            p = self._resolve_safe(rel)
            for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                if symbol in line:
                    hits.append({"file": rel, "line": idx, "text": line.strip()})
        return hits[:12]


def run_triage_agent(
    workspace_dir: Path | str,
    issue_description: str = "Investigate failing test suite and propose a targeted fix.",
    max_steps: int = 8,
) -> dict[str, Any]:
    """Execute a bounded multi-step tool loop to diagnose a broken repository."""
    root = Path(workspace_dir).resolve()
    tools = SafeWorkspaceTools(root)
    steps: list[AgentStep] = []
    seen_calls: set[tuple[str, str]] = set()

    def record(phase: str, tool: str, args: dict[str, Any], obs: str, excerpt: str) -> None:
        if len(steps) >= max_steps:
            return
        steps.append(
            AgentStep(
                step=len(steps) + 1,
                phase=phase,
                tool=tool,
                args=args,
                observation_summary=obs,
                output_excerpt=excerpt[:1200],
            )
        )

    # Step 1: Discover repository layout
    files = tools.list_files()
    record(
        "PLAN_AND_DISCOVER",
        "list_files",
        {},
        f"Discovered {len(files)} workspace files.",
        "\n".join(files),
    )

    # Step 2: Execute test suite to ground diagnosis in real failure output
    test_res = tools.run_tests()
    record(
        "OBSERVE_FAILURE",
        "run_tests",
        {"cmd": "pytest -q --tb=short"},
        "All tests already pass." if test_res["passed"] else f"Test suite failed (exit {test_res['returncode']}).",
        test_res["output"],
    )

    if test_res["passed"]:
        return {
            "status": "healthy",
            "issue_description": issue_description,
            "workspace": str(root.name),
            "steps": [asdict(s) for s in steps],
            "root_cause": None,
            "patch_proposal": "No failing tests detected; no patch required.",
        }

    # Step 3: Parse failing test and tracebacks (distinguish source files vs test files)
    trace_hits = TRACE_FILE_LINE_RE.findall(test_res["output"])
    failed_tests = FAILED_TEST_RE.findall(test_res["output"])

    source_hits = [(f, int(ln)) for f, ln in trace_hits if not Path(f).name.startswith("test_")]
    test_hits = [(f, int(ln)) for f, ln in trace_hits if Path(f).name.startswith("test_")]

    target_file, target_line = (source_hits[0] if source_hits else test_hits[0]) if trace_hits else ("", 1)
    if target_file:
        call_key = ("read_file_lines", f"{target_file}:{target_line}")
        if call_key not in seen_calls and len(steps) < max_steps:
            seen_calls.add(call_key)
            snippet = tools.read_file_lines(target_file, target_line - 8, target_line + 8)
            record(
                "INSPECT_SOURCE",
                "read_file_lines",
                {"path": target_file, "start": max(1, target_line - 8), "end": target_line + 8},
                f"Inspected suspect region around {target_file}:{target_line}.",
                snippet,
            )

    if test_hits and len(steps) < max_steps:
        tf, tln = test_hits[0]
        call_key = ("read_file_lines", f"{tf}:{tln}")
        if call_key not in seen_calls:
            seen_calls.add(call_key)
            tsnip = tools.read_file_lines(tf, tln - 6, tln + 6)
            record(
                "INSPECT_TEST_ASSERTION",
                "read_file_lines",
                {"path": tf, "start": max(1, tln - 6), "end": tln + 6},
                f"Checked failing test assertion at {tf}:{tln}.",
                tsnip,
            )

    # Step 4: Symbol reference search for impact radius
    def_match = re.search(r"def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", "\n".join(s.output_excerpt for s in steps))
    symbol_name = def_match.group(1) if def_match else (failed_tests[0].split("::")[-1] if failed_tests else "")
    callers = []
    if symbol_name and len(steps) < max_steps:
        callers = tools.search_code(symbol_name)
        record(
            "IMPACT_RADIUS",
            "search_code",
            {"symbol": symbol_name},
            f"Found {len(callers)} references to '{symbol_name}' across repo.",
            "\n".join(f"{h['file']}:{h['line']} -> {h['text']}" for h in callers),
        )

    # Step 5: Synthesize grounded diagnosis & concrete patch recommendation
    excerpt_all = test_res["output"]
    if "ZeroDivisionError" in excerpt_all:
        diagnosis = f"Unhandled division by zero inside {target_file}:{target_line} when input collection/denominator is empty or 0."
        proposal = f"Add an explicit empty/zero guard in `{symbol_name or target_file}` before dividing and return 0.0 or raise a clear ValueError."
    elif "IndexError" in excerpt_all or "KeyError" in excerpt_all:
        diagnosis = f"Missing bounds/key check at {target_file}:{target_line}."
        proposal = f"Validate key/length before indexing in `{symbol_name or target_file}` (use `.get()` or explicit empty check)."
    elif "AssertionError" in excerpt_all:
        diagnosis = f"Logic/boundary mismatch surfaced in {failed_tests[0] if failed_tests else target_file} (traceback points to {target_file}:{target_line})."
        proposal = f"Review comparison/boundary logic in `{target_file}:{target_line}` against the failing assertion in `{test_hits[0][0] if test_hits else 'tests'}`."
    else:
        diagnosis = f"Test failure localized to {target_file}:{target_line}."
        proposal = f"Inspect `{target_file}:{target_line}` and re-run `pytest` after fixing."

    record(
        "SYNTHESIZE_VERDICT",
        "propose_fix",
        {"target": f"{target_file}:{target_line}"},
        diagnosis,
        proposal,
    )

    return {
        "status": "diagnosed",
        "issue_description": issue_description,
        "workspace": str(root.name),
        "steps_taken": len(steps),
        "max_steps": max_steps,
        "failing_tests": failed_tests,
        "suspect_location": f"{target_file}:{target_line}" if target_file else None,
        "root_cause": diagnosis,
        "patch_proposal": proposal,
        "impact_references": callers,
        "steps": [asdict(s) for s in steps],
    }
