"""CLI: python -m validator <file.json> [...] [--json]

Tự nhận biết file là Graph IR hay rubric. Exit code 1 nếu có lỗi.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .registry import load_registry
from .templates import is_template, validate_template
from .validate import is_rubric, validate_graph, validate_rubric


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m validator", description="Static Validator cho Graph IR v1.5, rubric và mẫu agent")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true", help="in lỗi dạng JSON")
    args = parser.parse_args(argv)

    registry = load_registry()
    report: dict[str, list[dict]] = {}
    for path in args.files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if is_template(doc):
            issues = validate_template(doc, registry)
        elif is_rubric(doc):
            issues = validate_rubric(doc, registry)
        else:
            issues = validate_graph(doc, registry)
        report[str(path)] = [i.to_dict() for i in issues]
        if not args.json:
            status = "OK" if not issues else f"{len(issues)} lỗi"
            print(f"{path}: {status}")
            for issue in issues:
                print(f"  - {issue}")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if any(report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
