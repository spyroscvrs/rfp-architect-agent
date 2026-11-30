from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path
from typing import Any, Callable

JsonDict = dict[str, Any]
AiCallable = Callable[[JsonDict], JsonDict]

REPO_ROOT = Path(__file__).resolve().parents[2]
AGENTS_DIR = REPO_ROOT / "agents"
PROMPTS_DIR = REPO_ROOT / "prompts"


def load_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def load_agent_brief(name: str) -> str:
    return load_text(AGENTS_DIR / f"{name}.md")


def load_prompt(name: str) -> str:
    return load_text(PROMPTS_DIR / name)


def build_specialist_payload(
    *,
    task: str,
    title: str,
    documents: list[dict[str, Any]],
    baseline: dict[str, Any],
    current: dict[str, Any],
    stage: str = "initial",
    feedback: str | None = None,
) -> JsonDict:
    return {
        "task": task,
        "stage": stage,
        "title": title,
        "prompt": specialist_prompt(task),
        "documents": documents,
        "baseline": baseline,
        "current": current,
        "feedback": feedback or "",
    }


def specialist_prompt(task: str) -> str:
    task_to_agent = {
        "requirements_analyst": "requirements-analyst",
        "implied_requirements_analyst": "implied-requirements-analyst",
        "assumptions_guardian": "assumptions-guardian",
        "storyboard_architect": "storyboard-architect",
        "slide_strategist": "slide-strategist",
        "visual_strategist": "visual-strategist",
        "diagram_architect": "diagram-architect",
        "coverage_mapper": "coverage-mapper",
        "response_red_team": "response-red-team",
        "workflow_conductor": "workflow-conductor",
        "red_flag_auditor": "red-flag-auditor",
    }
    agent_name = task_to_agent.get(task, "rfp-architect")
    wrapper = load_prompt("agentic-specialist-run.md")
    brief = load_agent_brief(agent_name)
    return f"{wrapper}\n\n{brief}".strip()


def public_document_packet(documents: list[Any], evidence_char_limit: int = 3500) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for document in documents:
        content = getattr(document, "content", "") or ""
        output.append(
            {
                "path": getattr(document, "path", ""),
                "suffix": getattr(document, "suffix", ""),
                "status": getattr(document, "status", ""),
                "extraction_method": getattr(document, "extraction_method", ""),
                "artifact_path": getattr(document, "artifact_path", None),
                "structured_artifact_path": getattr(document, "structured_artifact_path", None),
                "evidence_excerpt": content[:evidence_char_limit],
            }
        )
    return output


def _command_invoker(command: str, payload: JsonDict) -> JsonDict:
    completed = subprocess.run(
        shlex.split(command),
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or completed.stdout.strip() or f"LLM command failed: {command}")
    stdout = completed.stdout.strip()
    if not stdout:
        raise RuntimeError(f"LLM command returned no output: {command}")
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"LLM command returned invalid JSON: {command}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("LLM command must return a JSON object.")
    return data


def resolve_ai_callable(explicit: AiCallable | None = None, command: str | None = None) -> AiCallable | None:
    if explicit is not None:
        return explicit
    resolved_command = command or os.environ.get("RFP_ARCHITECT_LLM_COMMAND")
    if not resolved_command:
        return None
    return lambda payload: _command_invoker(resolved_command, payload)
