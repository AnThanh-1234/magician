"""Graph patch: sửa graph mẫu mà không mất khả năng nâng cấp (DD-01 mục 12, G01–G05, QS-16)."""

from __future__ import annotations

import copy
import json

import pytest

from validator import apply_patches, graph_hash, load_registry
from validator.registry import CONTRACTS_DIR

PATCHES = sorted(CONTRACTS_DIR.glob("domain_packs/*/examples/patches/*.json"))
REJECT_EMAIL = CONTRACTS_DIR / "domain_packs" / "hr" / "examples" / "patches" / "wf_tenant_b_reject_email.json"
TEMPLATE = ("tpl_hr_screening_invite", "2.0.0")


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def doc():
    return json.loads(REJECT_EMAIL.read_text(encoding="utf-8"))


def _empty(ops):
    return {"workflow_id": "wf_tenant_x", "base": {"template_id": TEMPLATE[0], "version": TEMPLATE[1]}, "patches": ops}


def _rules(result):
    return {i.rule for i in result.issues}


def _edges(graph, node_id):
    return sorted((e["from"], e["to"], e.get("when")) for e in graph["edges"] if node_id in (e["from"], e["to"]))


@pytest.mark.parametrize("path", PATCHES, ids=lambda p: p.name)
def test_example_patches_apply_cleanly(path, registry):
    result = apply_patches(json.loads(path.read_text(encoding="utf-8")), registry)
    assert result.issues == [], "\n".join(map(str, result.issues))


def test_insert_between_rewires_the_branch(doc, registry):
    g = apply_patches(doc, registry).graph
    assert ("route_candidate", "x_draft_reject_email", "case:reject") in _edges(g, "route_candidate")
    assert ("x_approve_reject_email", "x_send_reject_email", "approved") in _edges(g, "x_send_reject_email")
    assert ("x_send_reject_email", "log_rejected", None) in _edges(g, "log_rejected")
    assert ("route_candidate", "log_rejected", "case:reject") not in _edges(g, "log_rejected")
    body = next(n for n in g["nodes"] if n["id"] == "screen_each_cv")["body"]
    assert {"x_draft_reject_email", "x_approve_reject_email", "x_send_reject_email"} <= set(body)
    assert next(n for n in g["nodes"] if n["id"] == "screen_each_cv")["max_concurrency"] == 10


def test_template_is_not_modified(doc, registry):
    before = copy.deepcopy(registry.templates[TEMPLATE])
    apply_patches(doc, registry)
    assert registry.templates[TEMPLATE] == before


def test_deterministic_hash(doc, registry):
    """G05 / QS-16: cùng mẫu + cùng patch luôn ra cùng graph."""
    a, b = apply_patches(doc, registry), apply_patches(copy.deepcopy(doc), registry)
    assert a.resolved_hash == b.resolved_hash == graph_hash(a.graph)


def test_cannot_insert_send_without_approval(doc, registry):
    """QS-16: AI sinh patch gửi mail mà bỏ bước duyệt → V09 chặn, không publish được."""
    ops = doc["patches"][0]
    ops["nodes"] = [ops["nodes"][0], ops["nodes"][2]]
    del ops["nodes"][1]["requires_approval"]
    ops["nodes"][1]["input_mapping"]["email"] = {"ref": "nodes.x_draft_reject_email.output", "type": "object"}
    assert "V09" in _rules(apply_patches(doc, registry))


def test_unknown_template_version(doc, registry):
    doc["base"]["version"] = "3.0.0"
    assert _rules(apply_patches(doc, registry)) == {"G01"}


def test_schema_error(registry):
    assert _rules(apply_patches(_empty([{"op": "rename", "node": "parse_cv"}]), registry)) == {"G01"}


def test_anchor_missing(registry):
    """Khi rebase lên mẫu mới đã bỏ node anchor: báo ANCHOR_MISSING (G02), không tự đoán."""
    op = {"op": "insert_after", "anchor": "log_screened_out", "nodes": [{"id": "x_a", "type": "switch"}]}
    result = apply_patches(_empty([op]), registry)
    assert _rules(result) == {"G02"}


def test_edge_missing(registry):
    op = {"op": "insert_between", "from": "route_candidate", "to": "log_rejected", "when": "case:hold"}
    op["nodes"] = [{"id": "x_a", "type": "switch"}]
    assert _rules(apply_patches(_empty([op]), registry)) == {"G02"}


def test_insert_after_branching_node_is_ambiguous(registry):
    op = {"op": "insert_after", "anchor": "route_candidate", "nodes": [{"id": "x_a", "type": "switch"}]}
    assert _rules(apply_patches(_empty([op]), registry)) == {"G02"}


def test_new_node_needs_custom_prefix(doc, registry):
    doc["patches"][0]["nodes"][0]["id"] = "draft_reject_email"
    assert _rules(apply_patches(doc, registry)) == {"G03"}


def test_remove_requires_permission(registry):
    assert _rules(apply_patches(_empty([{"op": "remove", "node": "hr_approve_email"}]), registry)) == {"G03"}


def test_remove_allowed_node(registry):
    result = apply_patches(_empty([{"op": "remove", "node": "log_reviewer_rejected"}]), registry)
    assert result.issues == []
    assert all(n["id"] != "log_reviewer_rejected" for n in result.graph["nodes"])
    assert all(e.get("when") != "rejected" for e in result.graph["edges"])


def test_set_requires_permission(registry):
    op = {"op": "set", "node": "send_email", "field": "requires_approval", "value": "shortlist_review"}
    assert _rules(apply_patches(_empty([op]), registry)) == {"G03"}


def test_set_value_still_checked_by_graph_schema(registry):
    op = {"op": "set", "node": "screen_each_cv", "field": "max_concurrency", "value": 500}
    assert _rules(apply_patches(_empty([op]), registry)) == {"V01"}
