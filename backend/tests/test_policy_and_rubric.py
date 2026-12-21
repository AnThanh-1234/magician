from __future__ import annotations

import copy

import pytest

from validator import load_registry, validate_rubric
from validator.policy import find_sensitive_terms, normalize_tokens

TERMS = ["gioi tinh", "tuoi", "age", "nam sinh", "que quan", "anh chan dung"]


@pytest.fixture(scope="module")
def registry():
    return load_registry()


def test_normalize_removes_vietnamese_diacritics():
    assert normalize_tokens("Năm_sinh Đà Nẵng") == ["nam", "sinh", "da", "nang"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Ưu tiên ứng viên dưới 30 tuổi", ["tuoi"]),
        ("Giới tính: Nam", ["gioi tinh"]),
        ("birth_year", []),  # 'birth' không có trong TERMS rút gọn của test này
        ("max_age", ["age"]),
        ("Quê quán Hà Nội", ["que quan"]),
        ("Nộp kèm ảnh chân dung", ["anh chan dung"]),
    ],
)
def test_find_sensitive_terms(text, expected):
    assert find_sensitive_terms(text, TERMS) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Có ít nhất 2 năm kinh nghiệm Python",
        "Thành thạo tiếng Anh",  # 'anh' đứng một mình không phải 'ảnh chân dung'
        "Đã làm trang web (page) cho khách hàng",  # 'page' không khớp 'age'
        "Năm kinh nghiệm",  # 'năm' không khớp 'năm sinh'
    ],
)
def test_no_false_positive(text):
    assert find_sensitive_terms(text, TERMS) == []


BASE_RUBRIC = {
    "rubric_id": "rb_test",
    "title": "Test",
    "criteria": [
        {"id": "python", "description": "Có kinh nghiệm Python", "weight": 60},
        {"id": "sql", "description": "Biết SQL cơ bản", "weight": 40},
    ],
}


def test_rubric_ok(registry):
    assert validate_rubric(BASE_RUBRIC, registry) == []


def test_rubric_sensitive_criterion_is_blocked(registry):
    r = copy.deepcopy(BASE_RUBRIC)
    r["criteria"][1]["description"] = "Ứng viên nam, dưới 28 tuổi"
    assert "V11" in {i.rule for i in validate_rubric(r, registry)}


def test_rubric_weights_must_sum_to_100(registry):
    r = copy.deepcopy(BASE_RUBRIC)
    r["criteria"][1]["weight"] = 30
    assert {i.rule for i in validate_rubric(r, registry)} == {"R02"}


def test_rubric_duplicate_ids(registry):
    r = copy.deepcopy(BASE_RUBRIC)
    r["criteria"][1]["id"] = "python"
    assert "R02" in {i.rule for i in validate_rubric(r, registry)}


def test_rubric_schema_error(registry):
    r = copy.deepcopy(BASE_RUBRIC)
    del r["criteria"][0]["weight"]
    assert {i.rule for i in validate_rubric(r, registry)} == {"R01"}
