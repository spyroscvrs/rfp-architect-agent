from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import MARKITDOWN_SUFFIXES, TEXT_SUFFIXES, MarkItDownExtractor, analyze_workspace
from .workspace import ANALYSIS_OUTPUTS, init_workspace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RFP Architect local toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-workspace", help="Create a client workspace")
    init_parser.add_argument("workspace", type=Path, help="Path to the client workspace")

    analyze_parser = subparsers.add_parser("analyze", help="Prepare extracted evidence and Copilot drafting artifacts")
    analyze_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    analyze_parser.add_argument("--title", default=None, help="Optional RFP title override")

    doctor_parser = subparsers.add_parser("doctor", help="Show local toolkit readiness for VS Code Copilot workflows")
    doctor_parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain text")

    return parser


def doctor_payload() -> dict[str, object]:
    extractor = MarkItDownExtractor()
    return {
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


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "init-workspace":
        workspace = init_workspace(args.workspace)
        print(f"Workspace ready: {workspace}")
        return 0

    if args.command == "analyze":
        result = analyze_workspace(args.workspace, title=args.title)
        for item in ANALYSIS_OUTPUTS:
            print(f"{item['label']}: {getattr(result, item['attr'])}")
        return 0

    payload = doctor_payload()
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(payload["message"])
        print(f"Workflow mode: {payload['workflow_mode']}")
        print(f"Workspace ready: {payload['workspace_ready']}")
        print(f"Native text: {', '.join(payload['native_text_suffixes'])}")
        print(f"MarkItDown-supported: {', '.join(payload['markitdown_supported_suffixes'])}")
        print(f"Extraction support: {', '.join(payload['extraction_support_modes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
