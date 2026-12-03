"""Bounded, declarative whitelist interpreter. No executable expressions or SQL."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any

NUMERIC = {"integer", "decimal", "currency", "percentage"}
CHOICE = {"single_choice", "multiple_choice"}
TYPES = NUMERIC | CHOICE | {"text", "textarea", "boolean", "date"}
RULE_TYPES = {"REQUIRED", "MIN", "MAX", "RANGE", "COMPARE", "SUM_EQUAL", "CONDITIONAL_REQUIRED"}
OPS = {"EQ", "NE", "LT", "LTE", "GT", "GTE", "IN"}
MISSING = object()


def numeric(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("Nilai numerik harus integer atau string desimal, bukan float/boolean.")
    try:
        result = Decimal(value)
    except InvalidOperation:
        raise ValueError("Nilai numerik tidak valid.") from None
    if not result.is_finite():
        raise ValueError("NaN dan Infinity tidak diizinkan.")
    if len(result.as_tuple().digits) > 128 or abs(result.as_tuple().exponent) > 1000:
        raise ValueError("Literal numerik melampaui batas interpreter.")
    return result


def iso_date(value):
    import re

    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Tanggal harus dalam format YYYY-MM-DD.")
    return date.fromisoformat(value)


def validate_metadata(data):
    kind, config = data["answer_type"], data.get("config", {})
    if kind not in TYPES or not isinstance(config, dict):
        raise ValueError("Tipe atau konfigurasi jawaban tidak didukung.")
    keys = {"na_reason_required"}
    if kind in NUMERIC:
        keys |= {"min", "max"}
        if kind != "integer":
            keys |= {"precision", "scale"}
        low = numeric(config["min"]) if "min" in config else None
        high = numeric(config["max"]) if "max" in config else None
        if low is not None and high is not None and low > high:
            raise ValueError("Batas minimum melebihi maksimum.")
        if kind == "integer" and any(
            v is not None and (v != v.to_integral_value() or not -(2**63) <= v < 2**63)
            for v in (low, high)
        ):
            raise ValueError("Batas integer harus bilangan bulat BIGINT.")
        if kind == "percentage" and any(v is not None and not 0 <= v <= 100 for v in (low, high)):
            raise ValueError("Batas persentase harus 0–100.")
        precision, scale = config.get("precision", 38), config.get("scale", 18)
        if kind != "integer" and (
            type(precision) is not int
            or type(scale) is not int
            or not 1 <= precision <= 38
            or not 0 <= scale <= min(18, precision)
        ):
            raise ValueError("Presisi 1–38 dan skala 0–18, tidak melebihi presisi.")
    elif kind in {"text", "textarea"}:
        keys |= {"max_length"}
        if "max_length" in config and (
            type(config["max_length"]) is not int or not 1 <= config["max_length"] <= 20000
        ):
            raise ValueError("Panjang maksimal teks harus 1–20.000.")
    elif kind == "date":
        keys |= {"min_date", "max_date"}
        low = iso_date(config["min_date"]) if "min_date" in config else None
        high = iso_date(config["max_date"]) if "max_date" in config else None
        if low and high and low > high:
            raise ValueError("Rentang tanggal tidak valid.")
    if set(config) - keys:
        raise ValueError("Konfigurasi tidak sesuai tipe jawaban.")
    if "na_reason_required" in config and type(config["na_reason_required"]) is not bool:
        raise ValueError("Pengaturan alasan N/A harus boolean.")
    options = data.get("options", [])
    if kind in CHOICE:
        if not options or len({o["code"] for o in options}) != len(options):
            raise ValueError("Pilihan harus terisi dan kode opsi harus unik.")
    elif options:
        raise ValueError("Opsi hanya untuk tipe pilihan.")
    aggregation = data["aggregation_type"]
    if aggregation in {"SUM", "AVG"} and kind not in NUMERIC:
        raise ValueError("SUM/AVG hanya untuk tipe numerik.")
    if aggregation in {"MIN", "MAX"} and kind not in NUMERIC | {"date"}:
        raise ValueError("MIN/MAX hanya untuk numerik atau tanggal.")


def typed_value(question, value):
    kind, config = question["answer_type"], question.get("config", {})
    if kind in NUMERIC:
        if kind == "integer" and not (
            type(value) is int
            or isinstance(value, str)
            and re.fullmatch(r"-?(0|[1-9][0-9]*)", value)
        ):
            raise ValueError("Jawaban harus bilangan bulat eksplisit.")
        result = numeric(value)
        if kind == "integer" and not -(2**63) <= result < 2**63:
            raise ValueError("Integer melebihi batas BIGINT.")
        if kind == "percentage" and not 0 <= result <= 100:
            raise ValueError("Persentase harus 0–100.")
        if "min" in config and result < numeric(config["min"]):
            raise ValueError("Jawaban kurang dari batas minimum.")
        if "max" in config and result > numeric(config["max"]):
            raise ValueError("Jawaban melebihi batas maksimum.")
        if kind != "integer":
            scale = config.get("scale", 18)
            precision = config.get("precision", 38)
            fraction = max(0, -result.as_tuple().exponent)
            integer = max(0, result.adjusted() + 1) if result else 0
            if fraction > scale or integer > precision - scale:
                raise ValueError("Jawaban melebihi presisi/skala desimal.")
        return result
    if kind in {"text", "textarea"}:
        if not isinstance(value, str) or len(value) > config.get("max_length", 20000):
            raise ValueError("Jawaban teks atau panjangnya tidak valid.")
        return value
    if kind == "boolean":
        if type(value) is not bool:
            raise ValueError("Boolean harus true atau false eksplisit.")
        return value
    if kind in CHOICE:
        options = {o["code"] for o in question.get("options", [])}
        values = value if kind == "multiple_choice" else [value]
        if (
            not isinstance(values, list)
            or any(not isinstance(v, str) or v not in options for v in values)
            or len(set(values)) != len(values)
        ):
            raise ValueError("Pilihan tidak sah atau terduplikasi.")
        return value
    if kind == "date":
        result = iso_date(value)
        if "min_date" in config and result < iso_date(config["min_date"]):
            raise ValueError("Tanggal sebelum batas minimum.")
        if "max_date" in config and result > iso_date(config["max_date"]):
            raise ValueError("Tanggal sesudah batas maksimum.")
        return result
    raise ValueError("Tipe jawaban tidak didukung.")


def bounded(expression):
    count = 0

    def walk(value, depth):
        nonlocal count
        count += 1
        if depth > 8 or count > 256:
            raise ValueError("Ekspresi terlalu dalam atau terlalu besar.")
        if isinstance(value, dict):
            for child in value.values():
                walk(child, depth + 1)
        elif isinstance(value, list):
            for child in value:
                walk(child, depth + 1)
        elif not isinstance(value, (str, int, bool, type(None))):
            raise ValueError("Literal aturan tidak didukung; gunakan string untuk desimal.")

    walk(expression, 0)


def question_kind(q):
    kind = q["answer_type"]
    return (
        "numeric"
        if kind in NUMERIC
        else "string"
        if kind in {"text", "textarea", "single_choice"}
        else kind
    )


def constant(value, kind):
    if kind == "numeric":
        return numeric(value)
    if kind == "date":
        return iso_date(value)
    if kind == "boolean" and type(value) is bool:
        return value
    if kind == "string" and isinstance(value, str):
        return value
    raise ValueError("Tipe konstanta tidak cocok dengan operand pertanyaan.")


def operand_info(operand, questions, refs):
    if not isinstance(operand, dict) or len(operand) != 1:
        raise ValueError("Operand harus referensi pertanyaan atau konstanta.")
    if "question" in operand:
        code = operand["question"]
        if not isinstance(code, str) or code not in questions:
            raise ValueError("Referensi pertanyaan tidak ditemukan.")
        refs.add(code)
        return question_kind(questions[code])
    if "constant" in operand:
        return None
    raise ValueError("Operand tidak ada dalam whitelist.")


def validate_condition(expr, questions, refs):
    if not isinstance(expr, dict):
        raise ValueError("Kondisi harus JSON deklaratif.")
    op = expr.get("operator")
    if op in {"AND", "OR"}:
        conditions = expr.get("conditions")
        if (
            set(expr) != {"operator", "conditions"}
            or not isinstance(conditions, list)
            or not 2 <= len(conditions) <= 20
        ):
            raise ValueError("AND/OR memerlukan 2–20 kondisi.")
        for condition in conditions:
            validate_condition(condition, questions, refs)
        return
    if op not in OPS or set(expr) != {"left", "operator", "right"}:
        raise ValueError("Operator atau struktur kondisi tidak didukung.")
    left, right = expr["left"], expr["right"]
    left_kind = operand_info(left, questions, refs)
    right_kind = operand_info(right, questions, refs)
    kind = left_kind or right_kind
    if (
        not kind
        or kind == "multiple_choice"
        or (left_kind and right_kind and left_kind != right_kind)
    ):
        raise ValueError(
            "Operand harus memiliki tipe kompatibel dan minimal satu referensi pertanyaan."
        )
    if op in {"LT", "LTE", "GT", "GTE"} and kind not in {"numeric", "date"}:
        raise ValueError("Perbandingan urutan hanya untuk angka/tanggal.")
    if op == "IN":
        if (
            left_kind is None
            or right_kind is not None
            or not isinstance(right["constant"], list)
            or not right["constant"]
        ):
            raise ValueError("IN memerlukan pertanyaan di kiri dan daftar konstanta di kanan.")
        for item in right["constant"]:
            constant(item, kind)
    else:
        if left_kind is None:
            constant(left["constant"], kind)
        if right_kind is None:
            constant(right["constant"], kind)


def validate_rules(question_list, rules):
    questions = {q["code"]: q for q in question_list}
    issues, seen, dependencies = [], set(), {}
    for rule in rules:
        code = rule["code"]
        try:
            if code in seen:
                raise ValueError("Kode aturan duplikat.")
            seen.add(code)
            kind, expr = rule["rule_type"], rule["expression"]
            bounded(expr)
            if kind not in RULE_TYPES or not isinstance(expr, dict):
                raise ValueError("Tipe atau ekspresi aturan tidak didukung.")
            refs = set()
            if kind == "COMPARE":
                validate_condition(expr, questions, refs)
            elif kind == "SUM_EQUAL":
                if (
                    set(expr) != {"questions", "target"}
                    or not isinstance(expr["questions"], list)
                    or not expr["questions"]
                    or len(set(expr["questions"])) != len(expr["questions"])
                ):
                    raise ValueError("SUM_EQUAL memerlukan daftar pertanyaan unik dan target.")
                for source in expr["questions"]:
                    if operand_info({"question": source}, questions, refs) != "numeric":
                        raise ValueError("SUM_EQUAL hanya untuk numerik.")
                target_kind = operand_info(expr["target"], questions, refs)
                if target_kind is None:
                    numeric(expr["target"]["constant"])
                elif target_kind != "numeric":
                    raise ValueError("Target SUM_EQUAL harus numerik.")
            else:
                target = expr.get("question")
                target_kind = operand_info({"question": target}, questions, refs)
                expected = {"question"}
                if kind in {"MIN", "MAX"}:
                    expected.add("value")
                    if target_kind != "numeric":
                        raise ValueError("MIN/MAX rule hanya untuk numerik.")
                    numeric(expr.get("value"))
                elif kind == "RANGE":
                    expected |= {"min", "max"}
                    if target_kind != "numeric" or numeric(expr.get("min")) > numeric(
                        expr.get("max")
                    ):
                        raise ValueError("Rentang rule tidak valid.")
                elif kind == "CONDITIONAL_REQUIRED":
                    expected.add("when")
                    condition_refs = set()
                    validate_condition(expr.get("when"), questions, condition_refs)
                    dependencies.setdefault(target, set()).update(condition_refs)
                if set(expr) != expected:
                    raise ValueError("Struktur rule tidak sesuai whitelist.")
        except (ValueError, TypeError, KeyError) as exc:
            issues.append({"rule_code": code, "message": str(exc)})
    visited, stack = set(), set()

    def visit(code):
        if code in stack:
            raise ValueError("Dependency cycle pada CONDITIONAL_REQUIRED.")
        if code in visited:
            return
        stack.add(code)
        for dependency in dependencies.get(code, ()):
            visit(dependency)
        stack.remove(code)
        visited.add(code)

    try:
        for code in dependencies:
            visit(code)
    except ValueError as exc:
        issues.append({"rule_code": "", "message": str(exc)})
    return issues


def evaluate(question_list, rules, answers, explanations):
    issues = validate_rules(question_list, rules)
    if issues:
        return {"configuration_errors": issues, "results": [], "blocking": True}
    questions = {q["code"]: q for q in question_list}
    values, states, results = {}, {}, []
    for unknown in answers.keys() - questions.keys():
        results.append(
            {
                "rule_code": "ANSWER_TYPE",
                "question_code": unknown,
                "outcome": "error",
                "blocking": True,
                "message": "Kode pertanyaan tidak dikenal.",
            }
        )
    for code, q in questions.items():
        answer = answers.get(code, {"state": "UNANSWERED"})
        values[code] = MISSING
        try:
            if not isinstance(answer, dict) or set(answer) - {"state", "value", "reason"}:
                raise ValueError("Struktur jawaban tidak valid.")
            if "reason" in answer and (
                not isinstance(answer["reason"], str) or len(answer["reason"]) > 2000
            ):
                raise ValueError("Alasan harus teks maksimal 2.000 karakter.")
            state = answer.get("state")
            states[code] = state
            if state == "ANSWERED":
                values[code] = typed_value(q, answer.get("value"))
            elif state in {"UNANSWERED", "NOT_APPLICABLE"}:
                if "value" in answer:
                    raise ValueError("Jawaban kosong/N/A tidak boleh memiliki nilai.")
                if state == "NOT_APPLICABLE" and (
                    not q["allow_na"]
                    or (
                        q.get("config", {}).get("na_reason_required")
                        and not str(answer.get("reason", "")).strip()
                    )
                ):
                    raise ValueError("N/A tidak diizinkan atau alasan wajib belum diisi.")
            else:
                raise ValueError("Status jawaban tidak valid.")
        except (ValueError, TypeError) as exc:
            states[code] = "INVALID"
            results.append(
                {
                    "rule_code": "ANSWER_TYPE",
                    "question_code": code,
                    "outcome": "error",
                    "blocking": True,
                    "message": str(exc),
                }
            )

    def required(code):
        value = values.get(code, MISSING)
        return states.get(code) == "NOT_APPLICABLE" or (
            value is not MISSING
            and value != []
            and not (isinstance(value, str) and not value.strip())
        )

    def operand(expr, kind):
        return values[expr["question"]] if "question" in expr else constant(expr["constant"], kind)

    def condition(expr):
        op = expr["operator"]
        if op in {"AND", "OR"}:
            items = [condition(child) for child in expr["conditions"]]
            return None if None in items else all(items) if op == "AND" else any(items)
        q = expr["left"].get("question") or expr["right"].get("question")
        kind = question_kind(questions[q])
        left = operand(expr["left"], kind)
        right = (
            [constant(v, kind) for v in expr["right"]["constant"]]
            if op == "IN"
            else operand(expr["right"], kind)
        )
        if left is MISSING or right is MISSING:
            return None
        if op == "EQ":
            return left == right
        if op == "NE":
            return left != right
        if op == "LT":
            return left < right
        if op == "LTE":
            return left <= right
        if op == "GT":
            return left > right
        if op == "GTE":
            return left >= right
        return left in right

    for code, q in questions.items():
        if q["required"] and states.get(code) != "INVALID" and not required(code):
            results.append(
                {
                    "rule_code": "METADATA_REQUIRED",
                    "question_code": code,
                    "outcome": "error",
                    "blocking": True,
                    "message": "Pertanyaan wajib belum dijawab.",
                }
            )
    for rule in rules:
        kind, expr = rule["rule_type"], rule["expression"]
        result: Any = None
        if kind == "COMPARE":
            result = condition(expr)
        elif kind == "REQUIRED":
            result = required(expr["question"])
        elif kind == "CONDITIONAL_REQUIRED":
            applies = condition(expr["when"])
            result = None if applies is None else not applies or required(expr["question"])
        elif kind == "SUM_EQUAL":
            summands = [values[c] for c in expr["questions"]]
            target = operand(expr["target"], "numeric")
            if all(v is not MISSING for v in summands) and target is not MISSING:
                with localcontext() as context:
                    context.prec = 64
                    result = sum(summands, Decimal(0)) == target
        else:
            value = values[expr["question"]]
            if value is not MISSING:
                if kind == "MIN":
                    result = value >= numeric(expr["value"])
                if kind == "MAX":
                    result = value <= numeric(expr["value"])
                if kind == "RANGE":
                    result = numeric(expr["min"]) <= value <= numeric(expr["max"])
        failed = result is False
        outcome = (
            "not_evaluated" if result is None else "passed" if result else rule["severity"].lower()
        )
        explanation_missing = (
            failed
            and rule["require_explanation"]
            and not explanations.get(rule["code"], "").strip()
        )
        results.append(
            {
                "rule_code": rule["code"],
                "outcome": outcome,
                "message": rule["message"],
                "explanation_required": bool(explanation_missing),
                "blocking": failed and (rule["severity"] == "ERROR" or explanation_missing),
            }
        )
    return {
        "configuration_errors": [],
        "results": results,
        "blocking": any(r["blocking"] for r in results),
    }
