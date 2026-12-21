"""Static Validator cho Graph IR v1.5 và rubric sàng lọc (SAD mục 6.4, bước 5).

Dùng chung cho CI (kiểm tra contracts/) và cho ai-compiler (vòng tự sửa).
"""

from .registry import ContractError, Registry, default_registry, load_registry
from .templates import validate_template
from .validate import Issue, validate_graph, validate_rubric

__all__ = [
    "ContractError",
    "Issue",
    "Registry",
    "default_registry",
    "load_registry",
    "validate_graph",
    "validate_rubric",
    "validate_template",
]
