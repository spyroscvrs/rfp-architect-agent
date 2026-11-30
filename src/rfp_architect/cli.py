from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import MARKITDOWN_SUFFIXES, TEXT_SUFFIXES, MarkItDownExtractor, analyze_workspace
from .workspace import ANALYSIS_OUTPUTS, init_workspace, workspace_is_initialized


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RFP Architect local toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-workspace", help="Deprecated compatibility command; use doctor <workspace> instead")
    init_parser.add_argument("workspace", type=Path, help="Path to the client workspace")

    analyze_parser = subparsers.add_parser("analyze", help="Prepare extracted evidence and Copilot drafting artifacts")
    analyze_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    analyze_parser.add_argument("--title", default=None, help="Optional RFP title override")

    doctor_parser = subparsers.add_parser("doctor", help="Show local toolkit readiness for VS Code Copilot workflows")
    doctor_parser.add_argument("workspace", nargs="?", type=Path, help="Optional workspace path to create or verify during doctor")
    doctor_parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain text")

    return parser


def doctor_payload(workspace: Path | None = None) -> dict[str, object]:
    extractor = MarkItDownExtractor()
    payload = {
        "markitdown_available": extractor.available,
        "workspace_ready": extractor.available,
        "workflow_mode": "vscode-copilot",
        "llm_selection": "managed-in-editor",
        "native_text_suffixes": sorted(TEXT_SUFFIXES),
        "markitdown_supported_suffixes": sorted(MARKITDOWN_SUFFIXES),
        "extraction_support_modes": [
            "markitdown-local",
            "sidecar-text",
            "native-text",
            "placeholder-transparent",
        ],
        "message": (
            "MarkItDown extraction is available. Open this repo in VS Code and use GitHub Copilot to drive the specialist workflow."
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

    if args.command == "init-workspace":
        print("init-workspace is deprecated. Run `python3 -m rfp_architect doctor <workspace>` instead.")
        return 2

    if args.command == "analyze":
        result = analyze_workspace(args.workspace, title=args.title)
        for item in ANALYSIS_OUTPUTS:
            print(f"{item['label']}: {getattr(result, item['attr'])}")
        return 0

    payload = doctor_payload(args.workspace)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(payload["message"])
        print(f"Workflow mode: {payload['workflow_mode']}")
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
