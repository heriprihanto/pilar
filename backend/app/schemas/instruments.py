from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from app.schemas.iam import StrictInput

AnswerType = Literal[
    "integer",
    "decimal",
    "currency",
    "percentage",
    "text",
    "textarea",
    "boolean",
    "single_choice",
    "multiple_choice",
    "date",
]
Aggregation = Literal["SUM", "MIN", "MAX", "AVG", "COUNT", "DISTRIBUTION", "NONE"]


class MasterCreate(StrictInput):
    owner_city_id: UUID
    code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    name: str = Field(min_length=1, max_length=200)


class SubcategoryCreate(MasterCreate):
    category_id: UUID


class MasterPatch(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    active: bool | None = None


class OptionInput(StrictInput):
    code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    label: str = Field(min_length=1, max_length=500)


class QuestionMetadata(StrictInput):
    category_id: UUID
    subcategory_id: UUID | None = None
    unit_id: UUID | None = None
    question_text: str = Field(min_length=1, max_length=10000)
    operational_definition: str = Field(min_length=1, max_length=20000)
    instructions: str = Field(default="", max_length=10000)
    data_coordination: str = Field(default="", max_length=5000)
    source_page: str = Field(default="", max_length=100)
    answer_type: AnswerType
    required: bool = False
    allow_na: bool = False
    config: dict[str, Any] = Field(default_factory=dict)
    aggregation_type: Aggregation = "NONE"
    compatibility_key: str = Field(default="", max_length=150)
    reviewed: bool = False
    options: list[OptionInput] = Field(default_factory=list, max_length=500)


class QuestionCreate(QuestionMetadata):
    owner_city_id: UUID
    code: str | None = Field(
        default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$"
    )


class QuestionPatch(StrictInput):
    active: bool


class InstrumentCreate(MasterCreate):
    pass


class VersionedMutation(StrictInput):
    row_version: int = Field(ge=1)


class InstrumentPatch(VersionedMutation):
    name: str = Field(min_length=1, max_length=200)


class InstrumentQuestionsInput(VersionedMutation):
    question_version_ids: list[UUID] = Field(max_length=500)


class RuleInput(StrictInput):
    code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    rule_type: Literal[
        "REQUIRED", "MIN", "MAX", "RANGE", "COMPARE", "SUM_EQUAL", "CONDITIONAL_REQUIRED"
    ]
    expression: dict[str, Any]
    severity: Literal["ERROR", "WARNING"] = "ERROR"
    message: str = Field(min_length=1, max_length=1000)
    require_explanation: bool = False


class InstrumentRulesInput(VersionedMutation):
    rules: list[RuleInput] = Field(max_length=1000)


class PreviewInput(StrictInput):
    answers: dict[str, Any] = Field(default_factory=dict, max_length=500)
    explanations: dict[str, str] = Field(default_factory=dict, max_length=1000)


class ImportPreviewInput(StrictInput):
    owner_city_id: UUID
    filename: str = Field(min_length=1, max_length=200)
    file_base64: str = Field(min_length=1, max_length=3_000_000)


class ImportCommitInput(ImportPreviewInput):
    file_hash: str = Field(pattern="^[0-9a-f]{64}$")
