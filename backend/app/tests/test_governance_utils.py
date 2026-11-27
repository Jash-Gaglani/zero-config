"""Tests for services/governance_utils.py — parse_aids"""
import pytest
from app.services.governance_utils import parse_aids


def test_comma_separated():
    result = parse_aids("a1000001, a1000002, a1000003")
    assert result == ["a1000001", "a1000002", "a1000003"]


def test_semicolon_separated():
    result = parse_aids("a1000001;a1000002;a1000003")
    assert result == ["a1000001", "a1000002", "a1000003"]


def test_newline_and_spaces():
    result = parse_aids("a1000006, a1000007\na1000008 a9999999 a1000003")
    assert "a1000006" in result
    assert "a1000007" in result
    assert "a1000008" in result
    assert "a9999999" in result
    assert "a1000003" in result


def test_mixed_separators():
    result = parse_aids("a1000001,a1000002; a1000003\ta1000004")
    assert result == ["a1000001", "a1000002", "a1000003", "a1000004"]


def test_deduplicates_order_preserving():
    result = parse_aids("a1000001 a1000002 a1000001 a1000003 a1000002")
    assert result == ["a1000001", "a1000002", "a1000003"]


def test_lowercases_input():
    result = parse_aids("A1000001 A1000002")
    assert result == ["a1000001", "a1000002"]


def test_invalid_format_filtered_out():
    # invalid formats are silently dropped; callers handle the separate invalid_format bucket
    result = parse_aids("a1000001 foo bar a1000002 a999999")
    assert "foo" not in result
    assert "bar" not in result
    assert "a999999" not in result  # 6 digits, not 7
    assert "a1000001" in result
    assert "a1000002" in result


def test_empty_string():
    assert parse_aids("") == []


def test_whitespace_only():
    assert parse_aids("   ") == []


def test_over_200_raises():
    aids = " ".join(f"a{1000000 + i:07d}" for i in range(201))
    with pytest.raises(ValueError, match="Too many AIDs"):
        parse_aids(aids)


def test_exactly_200_ok():
    aids = " ".join(f"a{1000000 + i:07d}" for i in range(200))
    result = parse_aids(aids)
    assert len(result) == 200
