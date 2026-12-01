"""Bounded user submissions and validated model output."""

import base64
import binascii
import io
import warnings
from typing import Literal
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CATEGORIES = {
    "code": ("code_quality", "security", "performance", "best_practices"),
    "design": ("visual_design", "usability", "accessibility", "best_practices"),
}
Category = Literal[
    "code_quality",
    "security",
    "performance",
    "best_practices",
    "visual_design",
    "usability",
    "accessibility",
]


class AIAuditCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["code", "design"]
    source: str = Field(default="", max_length=40000)
    language: str = Field(default="auto", max_length=40)
    context: str = Field(default="", max_length=2000)
    input_label: str = Field(
        default="Untitled submission", min_length=1, max_length=150
    )
    screenshot: str | None = Field(default=None, max_length=2800000)

    @field_validator("screenshot")
    @classmethod
    def valid_image(cls, value):
        if value is None:
            return value
        try:
            prefix, encoded = value.split(",", 1)
            formats = {
                "data:image/png;base64": "PNG",
                "data:image/jpeg;base64": "JPEG",
                "data:image/webp;base64": "WEBP",
            }
            if prefix not in formats:
                raise ValueError()
            raw = base64.b64decode(encoded, validate=True)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError()
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw)) as picture:
                    if (
                        picture.format != formats[prefix]
                        or max(picture.size) > 8192
                        or picture.width * picture.height > 16000000
                    ):
                        raise ValueError()
                    picture.verify()
        except (
            ValueError,
            OSError,
            binascii.Error,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ):
            raise ValueError(
                "Use a valid PNG, JPEG or WebP up to 2 MiB, 8192 px per side and 16 megapixels"
            ) from None
        return value

    @model_validator(mode="after")
    def meaningful_input(self):
        if self.kind == "code" and (not self.source.strip() or self.screenshot):
            raise ValueError(
                "Code audits require source code and do not accept screenshots"
            )
        if self.kind == "design" and not (self.source.strip() or self.screenshot):
            raise ValueError("Design audits require HTML/CSS or a screenshot")
        return self


class AIFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: Category
    severity: Literal["low", "medium", "high", "critical"]
    description: str = Field(min_length=1, max_length=1000)
    recommendation: str = Field(min_length=1, max_length=2000)


class AIResult(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    summary: str = Field(min_length=1, max_length=2000)
    findings: list[AIFinding] = Field(max_length=12)
