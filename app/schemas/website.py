import base64
import io
from typing import Annotated, Literal

from PIL import Image
from pydantic import Field, StringConstraints

from app.schemas.ai import AIFinding, AIAuditCreate
from app.schemas.autofix import Confirmed, Input

PageURL = Annotated[str, StringConstraints(min_length=1, max_length=1000)]
StyleValue = Annotated[str, StringConstraints(max_length=120)]


class WebsiteRequest(Input):
    urls: list[PageURL] = Field(min_length=1, max_length=3)
    share_capture: Confirmed


class Element(Input):
    tag: Literal["h1", "h2", "h3", "nav", "button", "a", "p"]
    text: str = Field(max_length=140)
    inNavigation: bool
    fontSize: StyleValue
    color: StyleValue
    background: StyleValue
    margin: StyleValue
    padding: StyleValue
    x: int
    y: int
    width: int = Field(ge=0)


class Capture(Input):
    viewport: Literal["desktop", "mobile"]
    page_height: int = Field(ge=1, le=100000000)
    scroll_width: int = Field(ge=1, le=100000000)
    elements: list[Element] = Field(max_length=32)
    screenshots: list[Annotated[str, StringConstraints(max_length=200000)]] = Field(
        min_length=1, max_length=2
    )

    @classmethod
    def validated(cls, data, width, height):
        result = cls.model_validate(data)
        for screenshot in result.screenshots:
            if not screenshot.startswith("data:image/jpeg;base64,"):
                raise ValueError("Unexpected capture format")
            AIAuditCreate.valid_image(screenshot)
            with Image.open(
                io.BytesIO(base64.b64decode(screenshot.split(",", 1)[1]))
            ) as image:
                if image.size != (width, height):
                    raise ValueError("Unexpected capture dimensions")
        return result


class WebsiteFinding(AIFinding):
    page: int = Field(ge=1, le=3)
    viewport: Literal["desktop", "mobile"]
    section: str = Field(min_length=1, max_length=140)
    why: str = Field(min_length=1, max_length=400)


class WebsiteResult(Input):
    summary: str = Field(min_length=1, max_length=1000)
    findings: list[WebsiteFinding] = Field(max_length=12)
