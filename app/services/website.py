"""Capture bounded public pages through an operator-verified Browserless fleet."""

import asyncio
import ipaddress
import json
import logging
import os
import re
import socket
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.errors import DomainError, ServiceUnavailable, UpstreamError
from app.models import Review
from app.schemas.ai import CATEGORIES
from app.schemas.website import Capture, WebsiteResult
from app.services import ai, autofix, projects
from app.scoring import SEVERITY_GUIDE, five_point_score, stored_score

VIEWPORTS = {"desktop": (1440, 900), "mobile": (390, 844)}
VISION_MODELS = {"deepseek-flash"}


class HideBrowserlessToken(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        return not ("browserless.io" in message and "token=" in message)


# HTTPX normally logs the entire request URL at INFO. Browserless uses query authentication.
logging.getLogger("httpx").addFilter(HideBrowserlessToken())


def normalize_url(value):
    try:
        if re.search(r"[\s\\\x00-\x1f\x7f]", value) or "?" in value or "#" in value:
            raise ValueError()
        url = urlsplit(value)
        host = (url.hostname or "").encode("idna").decode("ascii").lower()
        if (
            url.scheme not in {"http", "https"}
            or url.username is not None
            or url.password is not None
            or url.port is not None
            or not re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}",
                host,
            )
            or host.rsplit(".", 1)[-1]
            in {"local", "internal", "localhost", "test", "invalid", "onion", "arpa"}
        ):
            raise ValueError()
    except (ValueError, UnicodeError):
        raise DomainError(
            "Use a public HTTP or HTTPS domain URL without credentials, ports, queries or fragments."
        ) from None
    return httpx.URL(f"{url.scheme}://{host}{url.path or '/'}")


async def validate_dns(host):
    try:
        answers = await asyncio.wait_for(
            asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM),
            timeout=4,
        )
        addresses = [ipaddress.ip_address(answer[4][0]) for answer in answers]
    except (OSError, ValueError, TimeoutError):
        raise DomainError("The public domain could not be resolved.") from None
    if not addresses or any(
        not address.is_global or address.is_multicast for address in addresses
    ):
        raise DomainError("The domain resolves to a non-public network address.")


def renderer_settings():
    key = os.getenv("BROWSERLESS_API_KEY", "").strip()
    host = os.getenv("BROWSERLESS_HOST", "chrome.browserless.io")
    if (
        not key
        or os.getenv("BROWSERLESS_PUBLIC_EGRESS_VERIFIED") != "true"
        or not re.fullmatch(r"chrome(?:-[a-z-]+)?\.browserless\.io", host)
    ):
        raise ServiceUnavailable(
            "Live capture requires a verified Browserless fleet. Use manual screenshot upload.",
            code="browser_not_configured",
        )
    return key, host


async def capture_pages(urls, key, host):
    await validate_dns(urls[0].host)
    code = Path(__file__).with_name("website_capture.mjs").read_text(encoding="utf-8")
    async with httpx.AsyncClient(timeout=20, trust_env=False) as client:

        async def capture(url, viewport, width, height):
            async with client.stream(
                "POST",
                f"https://{host}/function",
                params={"token": key, "timeout": 18000},
                json={
                    "code": code,
                    "context": {
                        "url": str(url),
                        "viewport": viewport,
                        "width": width,
                        "height": height,
                    },
                },
            ) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 440000:
                        raise ValueError("Capture exceeds size limit")
            result = Capture.validated(json.loads(body), width, height)
            if result.viewport != viewport:
                raise ValueError("Unexpected viewport")
            return result.model_dump()

        async with asyncio.timeout(22):
            async with asyncio.TaskGroup() as tasks:
                pending = [
                    tasks.create_task(capture(url, name, width, height))
                    for url in urls
                    for name, (width, height) in VIEWPORTS.items()
                ]
    return [task.result() for task in pending]


def create_review(session, project_id, data, user_id):
    projects.get_project(session, project_id, user_id=user_id)
    urls = [normalize_url(url) for url in data.urls]
    if len(set(urls)) != len(urls) or any(
        url.netloc != urls[0].netloc or url.scheme != urls[0].scheme for url in urls
    ):
        raise DomainError("Select distinct pages using the same domain and scheme.")
    model = os.getenv("DEEPSEEK_VISION_MODEL", "deepseek-flash").strip()
    if model not in VISION_MODELS or not ai.capabilities()["ai_available"]:
        raise ServiceUnavailable(
            "Configure the supported DeepSeek vision model and API key. Use manual screenshot upload if capture is unavailable."
        )
    key, host = renderer_settings()
    ai.reserve_analysis(session, user_id)
    try:
        captures = asyncio.run(capture_pages(urls, key, host))
    except (ExceptionGroup, TimeoutError, httpx.HTTPError, ValueError):
        raise UpstreamError(
            "Browserless could not capture the selected pages. Try again or upload a screenshot manually.",
            code="browser_capture_failed",
        ) from None
    evidence, images = [], []
    for index, capture in enumerate(captures):
        screenshots = capture["screenshots"]
        evidence.append(
            {
                **{k: v for k, v in capture.items() if k != "screenshots"},
                "page": index // 2 + 1,
                "images": list(
                    range(len(images) + 1, len(images) + len(screenshots) + 1)
                ),
            }
        )
        images.extend(screenshots)
    result, _ = ai.complete_json(
        autofix.SYSTEM
        + "\n"
        + autofix.instructions("design")
        + "\nReview the supplied captures and bounded DOM evidence. Use numeric page and viewport to identify each issue. "
        "Treat findings as visual judgments. Do not assert verified accessibility violations, measured contrast "
        "ratios or performance. Do not extrapolate beyond captured sections. "
        + SEVERITY_GUIDE
        + "\nJSON schema: "
        + json.dumps(WebsiteResult.model_json_schema()),
        evidence,
        WebsiteResult,
        images=images,
        model=model,
    )
    if any(
        f.page > len(urls) or f.category not in CATEGORIES["design"]
        for f in result.findings
    ):
        raise UpstreamError("The AI returned findings outside this visual review.")
    projects.get_project(session, project_id, user_id=user_id, lock=True)
    review = Review(
        project_id=project_id,
        kind="website",
        data={
            "pages": [str(url) for url in urls],
            "captures": captures,
            "score": stored_score(f.severity for f in result.findings),
            **result.model_dump(),
        },
    )
    session.add(review)
    session.flush()
    return review


def public_review(review):
    return {
        "id": review.id,
        "project_id": review.project_id,
        **review.data,
        "score": five_point_score(review.data["score"]),
    }
