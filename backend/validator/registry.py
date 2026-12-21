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


class ContractError(Exception):
    """Contracts bị hỏng: lỗi của người viết pack, không phải lỗi của graph đang kiểm tra."""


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
    graph_validator: Draft202012Validator | None = None
    rubric_validator: Draft202012Validator | None = None
    template_validator: Draft202012Validator | None = None


def _read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _pack_dirs(contracts_dir: Path) -> list[Path]:
    dirs = [contracts_dir / "core"]
    packs_root = contracts_dir / "domain_packs"
    if packs_root.is_dir():
        dirs += sorted(p for p in packs_root.iterdir() if (p / "pack.json").is_file())
    return dirs


def _build_graph_validator(contracts_dir: Path) -> Draft202012Validator:
    schema_dir = contracts_dir / "core" / "graph_ir"
    graph = _read_json(schema_dir / "graph.schema.json")
    expression = _read_json(schema_dir / "expression.schema.json")
    refs = RefRegistry().with_resources(
        [
            (graph["$id"], Resource.from_contents(graph, default_specification=DRAFT202012)),
            (expression["$id"], Resource.from_contents(expression, default_specification=DRAFT202012)),
        ]
    )
    return Draft202012Validator(graph, registry=refs)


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

        types_dir = pack_dir / "types"
        if types_dir.is_dir():
            for path in sorted(types_dir.glob("*.json")):
                name = path.stem
                if name in reg.types:
                    raise ContractError(
                        f"Kiểu '{name}' khai báo trùng ở pack '{pack}' và '{reg.type_pack[name]}'"
                    )
                reg.types[name] = _read_json(path)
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
                )

    policy_dir = contracts_dir / "core" / "policy"
    reg.sensitive_terms = _read_json(policy_dir / "sensitive_terms.json")["terms"]
    reg.graph_validator = _build_graph_validator(contracts_dir)
    reg.rubric_validator = Draft202012Validator(_read_json(policy_dir / "rubric.schema.json"))
    reg.template_validator = Draft202012Validator(_read_json(contracts_dir / "core" / "agent_template.schema.json"))
    return reg


@lru_cache(maxsize=1)
def default_registry() -> Registry:
    return load_registry()
