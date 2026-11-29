from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import OPTIONAL_DOCLING_SUFFIXES, TEXT_SUFFIXES, DoclingExtractor, analyze_workspace
from .workspace import ANALYSIS_OUTPUTS, init_workspace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RFP Architect local toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-workspace", help="Create a client workspace")
    init_parser.add_argument("workspace", type=Path, help="Path to the client workspace")

    analyze_parser = subparsers.add_parser("analyze", help="Analyze the client workspace")
    analyze_parser.add_argument("workspace", type=Path, help="Path to the client workspace")
    analyze_parser.add_argument("--title", default=None, help="Optional RFP title override")

    doctor_parser = subparsers.add_parser("doctor", help="Show local parsing capability status")
    doctor_parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain text")

    return parser


def doctor_payload() -> dict[str, object]:
    extractor = DoclingExtractor()
    return {
        "docling_available": extractor.available,
        "native_text_suffixes": sorted(TEXT_SUFFIXES),
        "docling_supported_suffixes": sorted(OPTIONAL_DOCLING_SUFFIXES),
        "fallback_modes": [
            "sidecar-text",
            "native-text",
            "placeholder-transparent",
        ],
        "message": (
            "Docling extraction is available. Workstation is ready for binary document analysis."
            if extractor.available
            else "Docling is not available. Installation is incomplete for this toolkit until document extraction support is working."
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
        print(f"Native text: {', '.join(payload['native_text_suffixes'])}")
        print(f"Docling-supported: {', '.join(payload['docling_supported_suffixes'])}")
        print(f"Fallbacks: {', '.join(payload['fallback_modes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
