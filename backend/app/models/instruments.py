from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base
from app.models.iam import TimestampMixin


class CityOwned:
    owner_city_id: Mapped[UUID] = mapped_column(ForeignKey("regions.id"), index=True)


class Category(TimestampMixin, CityOwned, Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("id", "owner_city_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Subcategory(TimestampMixin, CityOwned, Base):
    __tablename__ = "subcategories"
    __table_args__ = (
        UniqueConstraint("category_id", "code"),
        UniqueConstraint("id", "category_id", "owner_city_id"),
        ForeignKeyConstraint(
            ["category_id", "owner_city_id"], ["categories.id", "categories.owner_city_id"]
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    category_id: Mapped[UUID] = mapped_column(index=True)
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Unit(TimestampMixin, CityOwned, Base):
    __tablename__ = "units"
    __table_args__ = (UniqueConstraint("id", "owner_city_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Question(TimestampMixin, CityOwned, Base):
    __tablename__ = "questions"
    __table_args__ = (UniqueConstraint("id", "owner_city_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class QuestionVersion(CityOwned, Base):
    __tablename__ = "question_versions"
    __table_args__ = (
        UniqueConstraint("question_id", "version"),
        UniqueConstraint("id", "question_id", "owner_city_id"),
        ForeignKeyConstraint(
            ["question_id", "owner_city_id"], ["questions.id", "questions.owner_city_id"]
        ),
        ForeignKeyConstraint(
            ["category_id", "owner_city_id"], ["categories.id", "categories.owner_city_id"]
        ),
        ForeignKeyConstraint(
            ["subcategory_id", "category_id", "owner_city_id"],
            ["subcategories.id", "subcategories.category_id", "subcategories.owner_city_id"],
        ),
        ForeignKeyConstraint(["unit_id", "owner_city_id"], ["units.id", "units.owner_city_id"]),
        CheckConstraint("version > 0", name="question_version_positive"),
        CheckConstraint(
            "answer_type IN ('integer','decimal','currency','percentage','text','textarea',"
            "'boolean','single_choice','multiple_choice','date')",
            name="question_answer_type",
        ),
        CheckConstraint(
            "aggregation_type IN ('SUM','MIN','MAX','AVG','COUNT','DISTRIBUTION','NONE')",
            name="question_aggregation",
        ),
        CheckConstraint(
            "reviewed = (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)", name="review_actor"
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    question_id: Mapped[UUID] = mapped_column(index=True)
    version: Mapped[int] = mapped_column(Integer)
    category_id: Mapped[UUID] = mapped_column(index=True)
    subcategory_id: Mapped[UUID | None] = mapped_column(index=True)
    unit_id: Mapped[UUID | None] = mapped_column(index=True)
    question_text: Mapped[str] = mapped_column(Text)
    operational_definition: Mapped[str] = mapped_column(Text)
    instructions: Mapped[str] = mapped_column(Text, default="")
    data_coordination: Mapped[str] = mapped_column(Text, default="")
    source_page: Mapped[str] = mapped_column(String(100), default="")
    answer_type: Mapped[str] = mapped_column(String(32))
    unit_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    required: Mapped[bool] = mapped_column(Boolean)
    allow_na: Mapped[bool] = mapped_column(Boolean)
    config: Mapped[dict] = mapped_column(JSONB)
    aggregation_type: Mapped[str] = mapped_column(String(32))
    compatibility_key: Mapped[str] = mapped_column(String(150), default="")
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class QuestionOption(Base):
    __tablename__ = "question_options"
    __table_args__ = (
        UniqueConstraint("question_version_id", "code"),
        CheckConstraint("sort_order >= 0", name="option_order"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    question_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("question_versions.id"), index=True
    )
    code: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer)


class Instrument(TimestampMixin, CityOwned, Base):
    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("code", "version"),
        UniqueConstraint("id", "owner_city_id"),
        CheckConstraint("version > 0 AND row_version > 0", name="instrument_versions_positive"),
        CheckConstraint("status IN ('DRAFT','PUBLISHED')", name="instrument_status"),
        CheckConstraint(
            "(status = 'PUBLISHED') = (published_at IS NOT NULL AND published_by IS NOT NULL)",
            name="instrument_publisher",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16), default="DRAFT")
    row_version: Mapped[int] = mapped_column(Integer, default=1)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class InstrumentQuestion(Base):
    __tablename__ = "instrument_questions"
    __table_args__ = (
        UniqueConstraint("instrument_id", "question_id", name="uq_instrument_questions_question"),
        UniqueConstraint("instrument_id", "sort_order", name="uq_instrument_questions_order"),
        ForeignKeyConstraint(
            ["instrument_id", "owner_city_id"], ["instruments.id", "instruments.owner_city_id"]
        ),
        ForeignKeyConstraint(
            ["question_version_id", "question_id", "owner_city_id"],
            [
                "question_versions.id",
                "question_versions.question_id",
                "question_versions.owner_city_id",
            ],
        ),
        CheckConstraint("sort_order >= 0", name="instrument_question_order"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_city_id: Mapped[UUID] = mapped_column(index=True)
    instrument_id: Mapped[UUID] = mapped_column(index=True)
    question_id: Mapped[UUID] = mapped_column(index=True)
    question_version_id: Mapped[UUID] = mapped_column(index=True)
    category_snapshot: Mapped[dict] = mapped_column(JSONB)
    subcategory_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    question_snapshot: Mapped[dict] = mapped_column(JSONB)
    sort_order: Mapped[int] = mapped_column(Integer)


class InstrumentRule(Base):
    __tablename__ = "instrument_rules"
    __table_args__ = (
        UniqueConstraint("instrument_id", "code"),
        CheckConstraint(
            "rule_type IN ('REQUIRED','MIN','MAX','RANGE','COMPARE','SUM_EQUAL',"
            "'CONDITIONAL_REQUIRED')",
            name="rule_type",
        ),
        CheckConstraint("severity IN ('ERROR','WARNING')", name="rule_severity"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    instrument_id: Mapped[UUID] = mapped_column(ForeignKey("instruments.id"), index=True)
    code: Mapped[str] = mapped_column(String(64))
    rule_type: Mapped[str] = mapped_column(String(32))
    expression: Mapped[dict] = mapped_column(JSONB)
    severity: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(String(1000))
    require_explanation: Mapped[bool] = mapped_column(Boolean, default=False)


class QuestionImportBatch(CityOwned, Base):
    __tablename__ = "question_import_batches"
    __table_args__ = (UniqueConstraint("owner_city_id", "file_hash"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    file_hash: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class QuestionSource(CityOwned, Base):
    __tablename__ = "question_sources"
    __table_args__ = (
        UniqueConstraint("owner_city_id", "row_identity"),
        ForeignKeyConstraint(
            ["question_id", "owner_city_id"], ["questions.id", "questions.owner_city_id"]
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    question_id: Mapped[UUID] = mapped_column(index=True)
    row_identity: Mapped[str] = mapped_column(String(64))
    original_json: Mapped[dict] = mapped_column(JSONB)


class QuestionImportRow(Base):
    __tablename__ = "question_import_rows"
    __table_args__ = (UniqueConstraint("batch_id", "source_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    batch_id: Mapped[UUID] = mapped_column(ForeignKey("question_import_batches.id"), index=True)
    source_id: Mapped[UUID] = mapped_column(ForeignKey("question_sources.id"), index=True)
    row_number: Mapped[int] = mapped_column(Integer)
