"""Static Validator cho Graph IR v1.6, policy, mẫu agent, job và graph patch (SAD 6.4 bước 5, DD-01).

Dùng chung cho CI (kiểm tra contracts/) và cho ai-compiler (vòng tự sửa).
"""

from .bindings import validate_job
from .learned_rules import validate_learned_rule, validate_learned_rule_set
from .org_agents import validate_agent_topology, validate_org_hierarchy, validate_scoped_agent
from .patches import PatchResult, apply_patches, graph_hash
from .policies import validate_approval_policy, validate_approval_preset, validate_scoring_policy, validate_tier_preset
from .registry import ContractError, Registry, default_registry, load_registry
from .runtime import (
    canonical_sha256,
    validate_artifact,
    validate_byok_config,
    validate_config_snapshot,
    validate_event,
    validate_manifest,
)
from .templates import validate_template
from .validate import Issue, validate_graph

__all__ = [
    "ContractError",
    "Issue",
    "PatchResult",
    "Registry",
    "apply_patches",
    "canonical_sha256",
    "default_registry",
    "graph_hash",
    "load_registry",
    "validate_agent_topology",
    "validate_approval_policy",
    "validate_approval_preset",
    "validate_artifact",
    "validate_byok_config",
    "validate_config_snapshot",
    "validate_event",
    "validate_graph",
    "validate_job",
    "validate_learned_rule",
    "validate_learned_rule_set",
    "validate_manifest",
    "validate_org_hierarchy",
    "validate_scoped_agent",
    "validate_scoring_policy",
    "validate_template",
    "validate_tier_preset",
]
