"""CLI: python -m validator <file.json> [...] [--json]

Tự nhận biết loại tài liệu: Graph IR, mẫu agent, scoring policy, tier preset, approval policy,
approval preset, job requisition, graph patch. Exit code 1 nếu có lỗi.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .bindings import is_job, validate_job
from .learned_rules import is_learned_rule, validate_learned_rule
from .org_agents import is_org_hierarchy, is_scoped_agent, validate_org_hierarchy, validate_scoped_agent
from .patches import apply_patches, is_patch
from .policies import validate_approval_policy, validate_approval_preset, validate_scoring_policy, validate_tier_preset
from .registry import Registry, load_registry
from .runtime import (
    is_artifact,
    is_byok_config,
    is_config_snapshot,
    is_event,
    is_manifest,
    validate_artifact,
    validate_byok_config,
    validate_config_snapshot,
    validate_event,
    validate_manifest,
)
from .templates import is_template, validate_template
from .validate import Issue, validate_graph


def _patch(doc: Any, reg: Registry) -> list[Issue]:
    return apply_patches(doc, reg).issues


def detect(doc: Any) -> tuple[str, Callable[[Any, Registry], list[Issue]]]:
    if is_template(doc):
        return "mẫu agent", validate_template
    if is_patch(doc):
        return "graph patch", _patch
    if is_job(doc):
        return "job", validate_job
    if is_learned_rule(doc):
        return "learned rule", validate_learned_rule
    if is_org_hierarchy(doc):
        return "org hierarchy", validate_org_hierarchy
    if is_scoped_agent(doc):
        return "scoped agent", validate_scoped_agent
    if is_byok_config(doc):
        return "byok config", validate_byok_config
    if is_artifact(doc):
        return "artifact", validate_artifact
    if is_manifest(doc):
        return "approval manifest", validate_manifest
    if is_config_snapshot(doc):
        return "config snapshot", validate_config_snapshot
    if is_event(doc):
        return "outbox event", validate_event
    if isinstance(doc, dict):
        policy_id, preset_id = str(doc.get("policy_id", "")), str(doc.get("preset_id", ""))
        if policy_id.startswith("sp_"):
            return "scoring policy", validate_scoring_policy
        if policy_id.startswith("ap_"):
            return "approval policy", validate_approval_policy
        if preset_id.startswith("tp_"):
            return "tier preset", validate_tier_preset
        if preset_id.startswith("apr_"):
            return "approval preset", validate_approval_preset
    return "graph", validate_graph


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    description = "Static Validator cho Graph IR v1.6, policy, mẫu agent, job, patch"
    parser = argparse.ArgumentParser(prog="python -m validator", description=description)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true", help="in lỗi dạng JSON")
    args = parser.parse_args(argv)

    registry = load_registry()
    report: dict[str, list[dict]] = {}
    for path in args.files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        kind, check = detect(doc)
        issues = check(doc, registry)
        report[str(path)] = [i.to_dict() for i in issues]
        if not args.json:
            status = "OK" if not issues else f"{len(issues)} lỗi"
            print(f"{path} ({kind}): {status}")
            for issue in issues:
                print(f"  - {issue}")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if any(report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
