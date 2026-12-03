from copy import deepcopy

import pytest

from app.services.rules import evaluate, typed_value, validate_metadata, validate_rules


def question(code="A", kind="integer", **extra):
    return {
        "code": code,
        "answer_type": kind,
        "required": False,
        "allow_na": False,
        "config": {},
        "options": [],
        "aggregation_type": "NONE",
        **extra,
    }


def rule(kind="COMPARE", expression=None, **extra):
    return {
        "code": "CHECK",
        "rule_type": kind,
        "expression": expression
        or {"left": {"question": "A"}, "operator": "LTE", "right": {"question": "B"}},
        "severity": "ERROR",
        "message": "Periksa jawaban.",
        "require_explanation": False,
        **extra,
    }


def answered(value):
    return {"state": "ANSWERED", "value": value}


@pytest.mark.parametrize("value,kind", [(0, "integer"), (False, "boolean"), ("0.00", "decimal")])
def test_zero_false_are_answers(value, kind):
    result = evaluate([question(kind=kind, required=True)], [], {"A": answered(value)}, {})
    assert not result["blocking"]


def test_unanswered_and_na_are_distinct():
    q = question(required=True, allow_na=True, config={"na_reason_required": True})
    assert evaluate([q], [], {}, {})["blocking"]
    assert evaluate([q], [], {"A": {"state": "NOT_APPLICABLE"}}, {})["blocking"]
    assert not evaluate([q], [], {"A": {"state": "NOT_APPLICABLE", "reason": "Tidak berlaku"}}, {})[
        "blocking"
    ]
    assert evaluate([q], [], {"A": {"state": "UNANSWERED", "value": 0}}, {})["blocking"]


def test_compare_empty_is_not_evaluated_and_bad_answer_type_blocks():
    questions = [question(), question("B")]
    assert (
        evaluate(questions, [rule()], {"A": answered(0)}, {})["results"][-1]["outcome"]
        == "not_evaluated"
    )
    assert evaluate(questions, [rule()], {"A": answered(True), "B": answered(0)}, {})["blocking"]
    assert evaluate(questions, [rule()], {"A": answered(2), "B": answered(1)}, {})["blocking"]


def test_warning_explanation_required():
    rules = [rule(severity="WARNING", require_explanation=True)]
    questions = [question(), question("B")]
    answers = {"A": answered(3), "B": answered(2)}
    assert evaluate(questions, rules, answers, {})["blocking"]
    result = evaluate(questions, rules, answers, {"CHECK": "Telah diperiksa"})
    assert not result["blocking"] and result["results"][-1]["outcome"] == "warning"


@pytest.mark.parametrize(
    "kind,expr",
    [
        ("REQUIRED", {"question": "A"}),
        ("MIN", {"question": "A", "value": 2}),
        ("MAX", {"question": "A", "value": 2}),
        ("RANGE", {"question": "A", "min": 0, "max": 2}),
        ("SUM_EQUAL", {"questions": ["A", "B"], "target": {"constant": "3"}}),
        (
            "CONDITIONAL_REQUIRED",
            {
                "question": "A",
                "when": {"left": {"question": "B"}, "operator": "EQ", "right": {"constant": 1}},
            },
        ),
    ],
)
def test_supported_rule_types(kind, expr):
    r = rule(kind, expr)
    questions = [question(), question("B")]
    assert not validate_rules(questions, [r])
    assert not evaluate(questions, [r], {"A": answered(2), "B": answered(1)}, {})["blocking"]


def test_conditional_required_and_nested_logic():
    condition = {
        "operator": "AND",
        "conditions": [
            {"left": {"question": "B"}, "operator": "GT", "right": {"constant": 0}},
            {"left": {"question": "B"}, "operator": "IN", "right": {"constant": [1, 2]}},
        ],
    }
    r = rule("CONDITIONAL_REQUIRED", {"question": "A", "when": condition})
    questions = [question(), question("B")]
    assert evaluate(questions, [r], {"B": answered(1)}, {})["blocking"]
    assert not evaluate(questions, [r], {"B": answered(0)}, {})["blocking"]


def test_rejects_unknown_refs_free_code_mismatched_types_and_cycle():
    qs = [question(), question("B", "boolean")]
    assert validate_rules(qs, [rule()])
    assert validate_rules(
        qs,
        [
            rule(
                expression={
                    "left": {"question": "MISSING"},
                    "operator": "EQ",
                    "right": {"constant": 1},
                }
            )
        ],
    )
    assert validate_rules(qs, [rule(expression={"code": "__import__('os').system('id')"})])

    def cond(code):
        return {"left": {"question": code}, "operator": "EQ", "right": {"constant": 1}}

    cycle = [
        rule("CONDITIONAL_REQUIRED", {"question": "A", "when": cond("C")}),
        rule("CONDITIONAL_REQUIRED", {"question": "C", "when": cond("A")}, code="OTHER"),
    ]
    assert validate_rules([question(), question("C")], cycle)


def test_expression_depth_and_duplicate_rules_rejected():
    r = rule()
    deep = deepcopy(r)
    for _ in range(10):
        deep["expression"] = {
            "operator": "AND",
            "conditions": [deep["expression"], r["expression"]],
        }
    assert validate_rules([question(), question("B")], [deep])
    assert validate_rules([question(), question("B")], [r, r])


@pytest.mark.parametrize(
    "kind,value",
    [
        ("integer", True),
        ("integer", 1.2),
        ("integer", 2**63),
        ("decimal", "NaN"),
        ("decimal", 0.1),
        ("percentage", "100.1"),
        ("boolean", 0),
        ("date", "2026-02-30"),
        ("text", None),
        ("date", "20261203"),
    ],
)
def test_invalid_typed_values(kind, value):
    with pytest.raises((ValueError, TypeError)):
        typed_value(question(kind=kind), value)


def test_decimal_precision_and_options():
    q = question(kind="decimal", config={"precision": 6, "scale": 2})
    assert str(typed_value(q, "1234.50")) == "1234.50"
    with pytest.raises(ValueError):
        typed_value(q, "12345.00")
    with pytest.raises(ValueError):
        typed_value(q, "1.001")
    q = question(kind="multiple_choice", options=[{"code": "YES", "label": "Ya"}])
    assert typed_value(q, ["YES"]) == ["YES"]
    with pytest.raises(ValueError):
        typed_value(q, ["YES", "YES"])
    with pytest.raises(ValueError):
        typed_value(q, ["UNKNOWN"])


def test_bigint_string_is_exact_and_blank_required_text_is_not_an_answer():
    assert str(typed_value(question(), "9223372036854775807")) == "9223372036854775807"
    with pytest.raises(ValueError):
        typed_value(question(), "1.0")
    assert evaluate([question(kind="text", required=True)], [], {"A": answered("   ")}, {})[
        "blocking"
    ]


def test_metadata_types_aggregation_config_validation():
    with pytest.raises(ValueError):
        validate_metadata(question(kind="text", aggregation_type="SUM"))
    with pytest.raises(ValueError):
        validate_metadata(question(config={"min": 10, "max": 2}))
    with pytest.raises(ValueError):
        validate_metadata(question(config={"sql": "SELECT 1"}))
    with pytest.raises(ValueError):
        validate_metadata(question(kind="single_choice"))


def test_decimal_sum_does_not_round_at_default_context_precision():
    questions = [question(kind="decimal"), question("B", "decimal")]
    constraint = rule(
        "SUM_EQUAL",
        {
            "questions": ["A", "B"],
            "target": {"constant": "24691357802469135780.246913578024691356"},
        },
    )
    value = "12345678901234567890.123456789012345678"
    result = evaluate(questions, [constraint], {"A": answered(value), "B": answered(value)}, {})
    assert not result["blocking"]


def test_nested_condition_with_empty_operand_is_not_evaluated():
    expression = {
        "operator": "OR",
        "conditions": [
            {"left": {"question": "A"}, "operator": "EQ", "right": {"constant": 1}},
            {"left": {"question": "B"}, "operator": "EQ", "right": {"constant": 1}},
        ],
    }
    result = evaluate(
        [question(), question("B")], [rule(expression=expression)], {"A": answered(1)}, {}
    )
    assert result["results"][-1]["outcome"] == "not_evaluated"
