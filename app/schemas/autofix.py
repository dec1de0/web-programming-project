from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
)
from typing import Annotated

from app.schemas.ai import AIFinding

MAX_FILES = 15
MAX_SOURCE = 40000
MAX_FILE = 12000
PathString = Annotated[str, StringConstraints(min_length=1, max_length=1024)]


def require_confirmation(value):
    if value is not True:
        raise ValueError("Explicit confirmation is required")
    return value


Confirmed = Annotated[Literal[True], BeforeValidator(require_confirmation)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Connection(Input):
    repository_url: str = Field(max_length=250)
    token: SecretStr = Field(min_length=20, max_length=255)


class ReviewRequest(Connection):
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    paths: list[PathString] = Field(min_length=1, max_length=MAX_FILES)
    focus: Literal["security", "quality", "design", "full"]
    share_source: Confirmed
    website_review_id: UUID | None = None
    confirm_website_repository: bool = Field(default=False, strict=True)


class RepositoryFinding(AIFinding):
    path: PathString
    line: int = Field(ge=1)
    explanation: str = Field(min_length=1, max_length=500)


class RepositoryResult(Input):
    findings: list[RepositoryFinding] = Field(max_length=12)


class GenerateRequest(Input):
    finding_ids: list[int] = Field(min_length=1, max_length=12)


class FileChange(Input):
    path: PathString
    content: str = Field(min_length=1, max_length=MAX_FILE)
    explanation: str = Field(min_length=1, max_length=300)
    benefit: str = Field(min_length=1, max_length=300)
    finding_ids: list[int] = Field(min_length=1, max_length=12)


class FixResult(Input):
    changes: list[FileChange] = Field(min_length=1, max_length=MAX_FILES)


class PublishRequest(Input):
    token: SecretStr = Field(min_length=20, max_length=255)
    proposal_id: UUID
    paths: list[PathString] = Field(min_length=1, max_length=MAX_FILES)
    approved: Confirmed
