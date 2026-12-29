"""Nạp contracts: pack `core` + mọi Domain Pack trong contracts/domain_packs/."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry as RefRegistry
from referencing import Resource
from referencing.jsonschema import DRAFT202012

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = REPO_ROOT / "contracts"

# Schema dùng chung, nạp vào một registry để $ref chéo giữa các file resolve được
_CORE_SCHEMAS = {
    "graph": "graph_ir/graph.schema.json",
    "expression": "graph_ir/expression.schema.json",
    "patch": "graph_ir/graph_patch.schema.json",
    "scoring_policy": "policy/scoring_policy.schema.json",
    "tier_preset": "policy/tier_preset.schema.json",
    "approval_policy": "policy/approval_policy.schema.json",
    "approval_preset": "policy/approval_preset.schema.json",
    "learned_rule": "policy/learned_rule.schema.json",
    "byok_config": "llm/byok_config.schema.json",
    "org_hierarchy": "org/org_hierarchy.schema.json",
    "scoped_agent": "org/scoped_agent.schema.json",
    "template": "agent_template.schema.json",
    "artifact": "approval/artifact.schema.json",
    "manifest": "approval/manifest.schema.json",
    "config_snapshot": "run/config_snapshot.schema.json",
    "event_envelope": "events/envelope.schema.json",
    "event:workflow.published": "events/workflow.published.schema.json",
    "event:run.created": "events/run.created.schema.json",
    "event:checkpoint.created": "events/checkpoint.created.schema.json",
    "event:operation.unknown": "events/operation.unknown.schema.json",
}


class ContractError(Exception):
    """Contracts bị hỏng: lỗi của người viết pack, không phải lỗi của tài liệu đang kiểm tra."""


@dataclass(frozen=True)
class Capability:
    name: str
    version: str
    side_effect: str  # none | internal | external
    idempotency: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any] | None
    pack: str
    connector_provider: str | None = None
    lite_auto_allowed: bool = False
    undo_capability: str | None = None


@dataclass
class Registry:
    contracts_dir: Path
    packs: list[str] = field(default_factory=list)
    types: dict[str, dict[str, Any]] = field(default_factory=dict)
    type_pack: dict[str, str] = field(default_factory=dict)
    capabilities: dict[str, Capability] = field(default_factory=dict)
    post_process: set[str] = field(default_factory=set)
    runtime_models: set[str] = field(default_factory=set)
    sensitive_terms: list[str] = field(default_factory=list)
    # Khai báo của Domain Pack (DD-01, DD-02)
    routes: set[str] = field(default_factory=set)
    system_routes: set[str] = field(default_factory=set)
    pack_routes: dict[str, set[str]] = field(default_factory=dict)
    example_graphs: dict[str, tuple[str, dict[str, Any]]] = field(default_factory=dict)  # workflow_id → (pack, graph)
    relations: dict[str, str] = field(default_factory=dict)  # relation → trường của job chứa người được gán
    approval_when: dict[str, Any] = field(default_factory=dict)  # ref được phép trong 'when' của approval policy
    context_scopes: dict[str, str] = field(default_factory=dict)  # tên scope → tên kiểu
    # Tài nguyên trong pack, khóa theo id (+ version)
    scoring_policies: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    approval_policies: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    approval_presets: dict[str, dict[str, Any]] = field(default_factory=dict)
    tier_presets: dict[str, dict[str, Any]] = field(default_factory=dict)
    templates: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    # Validator JSON Schema
    validators: dict[str, Draft202012Validator] = field(default_factory=dict)

    @property
    def graph_validator(self) -> Draft202012Validator:
        return self.validators["graph"]

    def latest_approval_policy(self, policy_id: str) -> dict[str, Any] | None:
        versions = [v for (pid, v) in self.approval_policies if pid == policy_id]
        return self.approval_policies[(policy_id, max(versions))] if versions else None


def _read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _pack_dirs(contracts_dir: Path) -> list[Path]:
    dirs = [contracts_dir / "core"]
    packs_root = contracts_dir / "domain_packs"
    if packs_root.is_dir():
        dirs += sorted(p for p in packs_root.iterdir() if (p / "pack.json").is_file())
    return dirs


def _build_validators(contracts_dir: Path) -> dict[str, Draft202012Validator]:
    core = contracts_dir / "core"
    docs = {name: _read_json(core / rel) for name, rel in _CORE_SCHEMAS.items()}
    refs = RefRegistry().with_resources(
        [(doc["$id"], Resource.from_contents(doc, default_specification=DRAFT202012)) for doc in docs.values() if "$id" in doc]
    )
    validators = {name: Draft202012Validator(doc, registry=refs) for name, doc in docs.items()}
    job_schema = contracts_dir / "domain_packs" / "hr" / "job_requisition.schema.json"
    if job_schema.is_file():
        validators["job"] = Draft202012Validator(_read_json(job_schema), registry=refs)
    return validators


def _load_dir(directory: Path) -> list[tuple[Path, Any]]:
    if not directory.is_dir():
        return []
    return [(path, _read_json(path)) for path in sorted(directory.glob("*.json"))]


def load_registry(contracts_dir: Path | None = None) -> Registry:
    contracts_dir = contracts_dir or CONTRACTS_DIR
    reg = Registry(contracts_dir=contracts_dir)
    capability_validator = Draft202012Validator(_read_json(contracts_dir / "core" / "capability.schema.json"))

    for pack_dir in _pack_dirs(contracts_dir):
        manifest = _read_json(pack_dir / "pack.json")
        pack = manifest["name"]
        reg.packs.append(pack)
        reg.post_process.update(manifest.get("post_process", []))
        reg.runtime_models.update(manifest.get("llm_models", {}).get("runtime", []))
        reg.routes.update(manifest.get("routes", []))
        reg.system_routes.update(manifest.get("system_routes", []))
        declared_routes = set(manifest.get("routes", [])) | set(manifest.get("decision_routes", []))
        if declared_routes:
            reg.pack_routes[pack] = declared_routes
        reg.relations.update(manifest.get("relations", {}))
        if "approval_when" in manifest:
            reg.approval_when = manifest["approval_when"]
        for scope, type_name in manifest.get("context_scopes", {}).items():
            if scope in reg.context_scopes:
                raise ContractError(f"Phạm vi ref '{scope}' khai báo trùng (pack '{pack}')")
            reg.context_scopes[scope] = type_name

        for path, doc in _load_dir(pack_dir / "types"):
            name = path.stem
            if name in reg.types:
                raise ContractError(f"Kiểu '{name}' khai báo trùng ở pack '{pack}' và '{reg.type_pack[name]}'")
            reg.types[name] = doc
            reg.type_pack[name] = pack

        caps_file = pack_dir / "capabilities.json"
        if caps_file.is_file():
            doc = _read_json(caps_file)
            errors = list(capability_validator.iter_errors(doc))
            if errors:
                raise ContractError(f"{caps_file}: {errors[0].message}")
            for c in doc["capabilities"]:
                if c["name"] in reg.capabilities:
                    raise ContractError(f"Capability '{c['name']}' khai báo trùng (pack '{pack}')")
                reg.capabilities[c["name"]] = Capability(
                    name=c["name"],
                    version=c["version"],
                    side_effect=c["side_effect"],
                    idempotency=c["idempotency"],
                    input_schema=c["input_schema"],
                    output_schema=c["output_schema"],
                    pack=pack,
                    connector_provider=c.get("connector_provider"),
                    lite_auto_allowed=bool(c.get("lite_auto_allowed", False)),
                    undo_capability=c.get("undo_capability"),
                )

        # Tài nguyên được lưu nguyên dạng; tính hợp lệ do validate_* kiểm tra (CI chạy trên từng file)
        for _, doc in _load_dir(pack_dir / "scoring_policies"):
            reg.scoring_policies[(doc.get("policy_id"), doc.get("version"))] = doc
        for _, doc in _load_dir(pack_dir / "approval_policies"):
            reg.approval_policies[(doc.get("policy_id"), doc.get("version"))] = doc
        for _, doc in _load_dir(pack_dir / "approval_presets"):
            reg.approval_presets[doc.get("preset_id")] = doc
        for _, doc in _load_dir(pack_dir / "tier_presets"):
            reg.tier_presets[doc.get("preset_id")] = doc
        for _, doc in _load_dir(pack_dir / "templates"):
            reg.templates[(doc.get("template_id"), doc.get("version"))] = doc
            g = doc.get("graph")
            if isinstance(g, dict) and "workflow_id" in g:
                reg.example_graphs.setdefault(g["workflow_id"], (pack, g))
        for _, doc in _load_dir(pack_dir / "examples"):
            if isinstance(doc, dict) and "workflow_id" in doc and "nodes" in doc:
                reg.example_graphs[doc["workflow_id"]] = (pack, doc)

    for cap in reg.capabilities.values():
        if cap.undo_capability and cap.undo_capability not in reg.capabilities:
            raise ContractError(f"Capability '{cap.name}' khai báo undo_capability '{cap.undo_capability}' không tồn tại")

    reg.sensitive_terms = _read_json(contracts_dir / "core" / "policy" / "sensitive_terms.json")["terms"]
    reg.validators = _build_validators(contracts_dir)
    return reg


@lru_cache(maxsize=1)
def default_registry() -> Registry:
    return load_registry()
