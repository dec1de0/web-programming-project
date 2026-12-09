from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BeforeValidator, ConfigDict, Field

from app.scoring import five_point_score
from app.schemas.common import RequestSchema

Grade = Annotated[float, Field(ge=0, le=5)]


class CodeAuditCreate(RequestSchema):
    kind: Literal["code"]
    input_label: str = Field(default="", max_length=150)
    source: str = Field(min_length=1, max_length=50000)


class DesignElement(RequestSchema):
    kind: Literal["text", "button", "input", "link"]
    label: str | None = Field(default=None, max_length=200)
    text_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    background_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    font_size: int = Field(gt=0, le=200)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)


class DesignAuditCreate(RequestSchema):
    kind: Literal["design"]
    input_label: str = Field(default="", max_length=150)
    elements: list[DesignElement] = Field(min_length=1, max_length=100)


AuditCreate = Annotated[
    CodeAuditCreate | DesignAuditCreate, Field(discriminator="kind")
]


class AuditRead(RequestSchema):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    kind: Literal["code", "design"]
    analyzer: str = "rules"
    model: str = ""
    summary: str = ""
    input_label: str = ""
    rules_version: str
    created_at: datetime
    initial_score: Annotated[Grade, BeforeValidator(five_point_score)]


class AuditList(RequestSchema):
    items: list[AuditRead]
    total: int
    offset: int
    limit: int


class ReportRead(RequestSchema):
    audit_id: UUID
    kind: Literal["code", "design"]
    initial_score: Grade
    current_score: Grade
    open_count: int
    resolved_count: int
    category_scores: dict[str, Grade] = Field(default_factory=dict)
    score_rule: str
