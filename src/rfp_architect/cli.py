from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .pipeline import MARKITDOWN_SUFFIXES, TEXT_SUFFIXES, MarkItDownExtractor, analyze_workspace
from .workspace import ANALYSIS_OUTPUTS, init_workspace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RFP Architect local toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-workspace", help="Create a client workspace")
    init_parser.add_argument("workspace", type=Path, help="Path to the client workspace")

    analyze_parser = subparsers.add_parser("analyze", help="Analyze the client workspace")
    analyze_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    analyze_parser.add_argument("--title", default=None, help="Optional RFP title override")
    analyze_parser.add_argument("--ai-command", default=None, help="Command bridge for the agentic specialist loop; overrides RFP_ARCHITECT_LLM_COMMAND")

    doctor_parser = subparsers.add_parser("doctor", help="Show local parsing capability status")
    doctor_parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain text")

    return parser


def doctor_payload() -> dict[str, object]:
    extractor = MarkItDownExtractor()
    return {
        "markitdown_available": extractor.available,
        "ai_command_configured": bool(os.environ.get("RFP_ARCHITECT_LLM_COMMAND")),
        "agentic_runtime_ready": extractor.available and bool(os.environ.get("RFP_ARCHITECT_LLM_COMMAND")),
        "native_text_suffixes": sorted(TEXT_SUFFIXES),
        "markitdown_supported_suffixes": sorted(MARKITDOWN_SUFFIXES),
        "extraction_support_modes": [
            "markitdown-local",
            "sidecar-text",
            "native-text",
            "placeholder-transparent",
        ],
        "message": (
            "MarkItDown extraction and the AI command bridge are configured. Workstation is ready for agentic RFP analysis."
            if extractor.available and os.environ.get("RFP_ARCHITECT_LLM_COMMAND")
            else "RFP Architect requires both MarkItDown extraction and an AI command bridge for full agentic analysis."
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
        result = analyze_workspace(args.workspace, title=args.title, ai_command=args.ai_command)
        for item in ANALYSIS_OUTPUTS:
            print(f"{item['label']}: {getattr(result, item['attr'])}")
        return 0

    payload = doctor_payload()
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(payload["message"])
        print(f"Agentic command configured: {payload['ai_command_configured']}")
        print(f"Agentic runtime ready: {payload['agentic_runtime_ready']}")
        print(f"Native text: {', '.join(payload['native_text_suffixes'])}")
        print(f"MarkItDown-supported: {', '.join(payload['markitdown_supported_suffixes'])}")
        print(f"Extraction support: {', '.join(payload['extraction_support_modes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
