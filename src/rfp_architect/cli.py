from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import (
    MARKITDOWN_SUFFIXES,
    PHASE_SEQUENCE,
    TEXT_SUFFIXES,
    MarkItDownExtractor,
    analyze_workspace,
    approve_current_phase,
    run_phase,
)
from .extraction import RapidOCRExtractor
from .workspace import ANALYSIS_OUTPUTS, init_workspace, workspace_is_initialized
from .workflow import final_review_digest_for_workspace, reopen_phase


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RFP Architect local toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze_parser = subparsers.add_parser("analyze", help="Prepare extracted evidence and Phase 1 review artifacts")
    analyze_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    analyze_parser.add_argument("--title", default=None, help="Optional RFP title override")

    doctor_parser = subparsers.add_parser("doctor", help="Show local toolkit readiness for VS Code Copilot workflows")
    doctor_parser.add_argument("workspace", nargs="?", type=Path, help="Optional workspace path to create or verify during doctor")
    doctor_parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain text")

    approve_parser = subparsers.add_parser("approve-phase", help="Approve the current phase and unlock the next one")
    approve_parser.add_argument("workspace", type=Path, help="Path to the client workspace")

    run_phase_parser = subparsers.add_parser("run-phase", help="Run the next unlocked runtime-enforced phase")
    run_phase_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    run_phase_parser.add_argument("phase", choices=PHASE_SEQUENCE[1:], help="Phase to execute")

    reopen_parser = subparsers.add_parser("reopen-phase", help="Invalidate an approved phase and every downstream approval")
    reopen_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    reopen_parser.add_argument("phase", choices=PHASE_SEQUENCE[1:5], help="Approved phase to reopen")

    digest_parser = subparsers.add_parser("review-digest", help="Print the portable final-review digest for specialist handoffs")
    digest_parser.add_argument("workspace", type=Path, help="Path to the client workspace")

    return parser


def doctor_payload(workspace: Path | None = None) -> dict[str, object]:
    extractor = MarkItDownExtractor()
    ocr_extractor = RapidOCRExtractor()
    payload = {
        "markitdown_available": extractor.available,
        "rapidocr_available": ocr_extractor.available,
        "workspace_ready": extractor.available,
        "workflow_mode": "vscode-copilot",
        "phase_runtime": "enforced",
        "llm_selection": "managed-in-editor",
        "native_text_suffixes": sorted(TEXT_SUFFIXES),
        "markitdown_supported_suffixes": sorted(MARKITDOWN_SUFFIXES),
        "extraction_support_modes": [
            "markitdown-local",
            "rapidocr-ocr",
            "ocr-sidecar-text",
            "sidecar-text",
            "native-text",
            "placeholder-transparent",
        ],
        "message": (
            "MarkItDown extraction is available. Open this repo in VS Code and use GitHub Copilot together with the runtime-enforced phase commands."
            if extractor.available
            else "RFP Architect requires MarkItDown in the local repo environment before VS Code Copilot can safely use this toolkit."
        ),
    }
    if workspace is not None:
        workspace = Path(workspace)
        was_initialized = workspace_is_initialized(workspace)
        init_workspace(workspace)
        payload["workspace"] = str(workspace)
        payload["workspace_status"] = "existing" if was_initialized else "created"
    return payload


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "analyze":
        result = analyze_workspace(args.workspace, title=args.title)
        for item in ANALYSIS_OUTPUTS:
            print(f"{item['label']}: {getattr(result, item['attr'])}")
        return 0

    if args.command == "approve-phase":
        status_path = approve_current_phase(args.workspace)
        print(f"Phase approval recorded: {status_path}")
        return 0

    if args.command == "run-phase":
        result = run_phase(args.workspace, args.phase)
        print(f"Phase executed: {result.phase}")
        for path in result.created_paths:
            print(path)
        print(f"Workflow status: {result.workflow_status_path}")
        return 0

    if args.command == "reopen-phase":
        status_path = reopen_phase(args.workspace, args.phase)
        print(f"Phase reopened; downstream approvals invalidated: {status_path}")
        return 0

    if args.command == "review-digest":
        print(final_review_digest_for_workspace(args.workspace))
        return 0

    payload = doctor_payload(args.workspace)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(payload["message"])
        print(f"Workflow mode: {payload['workflow_mode']}")
        print(f"Phase runtime: {payload['phase_runtime']}")
        print(f"Workspace ready: {payload['workspace_ready']}")
        if "workspace" in payload:
            print(f"Workspace: {payload['workspace']}")
            print(f"Workspace status: {payload['workspace_status']}")
        print(f"Native text: {', '.join(payload['native_text_suffixes'])}")
        print(f"MarkItDown-supported: {', '.join(payload['markitdown_supported_suffixes'])}")
        print(f"Extraction support: {', '.join(payload['extraction_support_modes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
