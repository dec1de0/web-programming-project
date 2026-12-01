"""Real PostgreSQL integration; provider HTTP is mocked, not silently replaced in the app."""

import base64
import io
import json
from uuid import uuid4
import httpx
import pytest
from PIL import Image
from app.services import ai
from app.schemas.ai import AIAuditCreate

RESULT = {
    "summary": "The supplied code contains a dynamic execution risk.",
    "findings": [
        {
            "category": "security",
            "severity": "high",
            "description": "eval() executes untrusted input on line 1",
            "recommendation": "Remove eval and use explicit parsing.",
        }
    ],
}


@pytest.fixture
def project(client):
    return client.post("/api/v1/projects", json={"name": "MVP project"}).json()["id"]


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-provider-key-not-real")
    calls = []

    async def request(payload, key):
        calls.append(payload)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(RESULT)},
                    }
                ]
            },
        )

    monkeypatch.setattr(ai, "_bounded_request", request)
    return calls


def test_frontend_routes_and_assets(client):
    for path in [
        "/",
        "/login",
        "/register",
        "/audit/new",
        "/analyzing",
        "/projects",
        f"/reports/{uuid4()}",
        f"/projects/{uuid4()}",
    ]:
        response = client.get(path)
        assert response.status_code == 200 and "BitRate" in response.text
        assert response.headers["content-type"].startswith("text/html")
        assert "script-src 'self'" in response.headers["content-security-policy"]
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/assets/style.css").status_code == 200
    assert client.get("/assets/../../.env").status_code == 404
    assert client.get("/.env").status_code == 404
    assert client.get("/api/v1/unknown").status_code == 404
    assert client.get("/ready").json()["database"] == "connected"
    assert client.get("/auth/me").json()["username"] == "test_owner"
    assert client.get("/auth/me").headers["cache-control"] == "no-store"


def test_ai_full_workflow(client, project, provider):
    r = client.post(
        f"/api/v1/projects/{project}/ai-audits",
        json={"kind": "code", "source": "eval(input())", "input_label": "script.py"},
    )
    assert r.status_code == 201, r.text
    audit = r.json()
    assert audit["initial_score"] == 80 and audit["analyzer"] == "deepseek"
    assert audit["summary"] == RESULT["summary"] and "source" not in audit
    assert provider[0]["response_format"] == {"type": "json_object"}
    assert provider[0]["messages"][1]["content"][0]["type"] == "text"
    aid = audit["id"]
    base = f"/api/v1/audits/{aid}"
    findings = client.get(base + "/findings").json()["items"]
    report = client.get(base + "/report").json()
    assert report["category_scores"]["security"] == 80
    assert (
        client.patch(
            base + "/findings/" + findings[0]["id"],
            json={"status": "resolved", "resolution_note": "Removed eval"},
        ).status_code
        == 200
    )
    assert client.get(base + "/report").json()["current_score"] == 100
    assert client.get(base + "/report").json()["category_scores"]["security"] == 100
    assert client.delete("/api/v1/projects/" + project).status_code == 204
    assert client.get(base).status_code == 404


def test_ai_requires_auth_and_ownership(client, anonymous_client, project, provider):
    body = {"kind": "code", "source": "x=1"}
    assert (
        client.post(f"/api/v1/projects/{uuid4()}/ai-audits", json=body).status_code
        == 404
    )
    c = {"username": "other_user", "password": "other-password-123"}
    anonymous_client.post("/auth/register", json=c)
    token = anonymous_client.post("/auth/login", json=c).json()["access_token"]
    assert (
        client.post(
            f"/api/v1/projects/{project}/ai-audits",
            json=body,
            headers={"Authorization": "Bearer " + token},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/projects/{project}/ai-audits",
            json=body,
            headers={"Authorization": "Bearer invalid"},
        ).status_code
        == 401
    )
    assert provider == []


def test_missing_ai_key(client, project, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert not client.get("/api/v1/capabilities").json()["ai_available"]
    r = client.post(
        f"/api/v1/projects/{project}/ai-audits", json={"kind": "code", "source": "x=1"}
    )
    assert r.status_code == 503
    assert client.get(f"/api/v1/projects/{project}/audits").json()["total"] == 0
    assert (
        client.post(
            f"/api/v1/projects/{project}/audits", json={"kind": "code", "source": "x=1"}
        ).status_code
        == 201
    )


@pytest.mark.parametrize(
    "status,expected", [(401, 503), (402, 503), (403, 503), (429, 429), (500, 502)]
)
def test_provider_errors_are_sanitized(
    client, project, provider, monkeypatch, status, expected
):
    async def fail(payload, key):
        return httpx.Response(
            status, text="sensitive provider details test-provider-key-not-real"
        )

    monkeypatch.setattr(ai, "_bounded_request", fail)
    r = client.post(
        f"/api/v1/projects/{project}/ai-audits",
        json={"kind": "code", "source": "secret_input"},
    )
    assert r.status_code == expected
    assert "sensitive" not in r.text and "test-provider-key" not in r.text
    assert client.get(f"/api/v1/projects/{project}/audits").json()["total"] == 0


@pytest.mark.parametrize(
    "content,finish",
    [
        ("not json", "stop"),
        (" ", "stop"),
        ("{}", "stop"),
        (json.dumps(RESULT), "length"),
        (
            json.dumps(
                {
                    "summary": "Wrong category",
                    "findings": [dict(RESULT["findings"][0], category="visual_design")],
                }
            ),
            "stop",
        ),
    ],
)
def test_invalid_ai_result_never_persisted(
    client, project, provider, monkeypatch, content, finish
):
    async def request(payload, key):
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": finish, "message": {"content": content}}]
            },
        )

    monkeypatch.setattr(ai, "_bounded_request", request)
    assert (
        client.post(
            f"/api/v1/projects/{project}/ai-audits",
            json={"kind": "code", "source": "x=1"},
        ).status_code
        == 502
    )
    assert client.get(f"/api/v1/projects/{project}/audits").json()["total"] == 0


def test_provider_timeout(client, project, provider, monkeypatch):
    async def fail(payload, key):
        raise TimeoutError()

    monkeypatch.setattr(ai, "_bounded_request", fail)
    assert (
        client.post(
            f"/api/v1/projects/{project}/ai-audits",
            json={"kind": "code", "source": "x=1"},
        ).status_code
        == 502
    )


def test_valid_screenshot_payload(client, project, provider, monkeypatch):
    b = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(b, format="PNG")
    screenshot = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()

    async def request(payload, key):
        assert payload["messages"][1]["content"][1]["image_url"]["url"] == screenshot
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "summary": "A plain white image; no UI can be assessed.",
                                    "findings": [],
                                }
                            )
                        },
                    }
                ]
            },
        )

    monkeypatch.setattr(ai, "_bounded_request", request)
    r = client.post(
        f"/api/v1/projects/{project}/ai-audits",
        json={"kind": "design", "screenshot": screenshot},
    )
    assert r.status_code == 201 and r.json()["initial_score"] == 100
    assert "screenshot" not in r.text


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "design"},
        {"kind": "code", "source": " "},
        {"kind": "design", "screenshot": "https://example.com/image.png"},
        {"kind": "design", "screenshot": "data:image/png;base64,PHNjcmlwdD4="},
        {"kind": "code", "source": "x" * 40001},
        {"kind": "code", "source": "safe", "owner_id": str(uuid4())},
    ],
)
def test_invalid_submissions(client, project, provider, body):
    r = client.post(f"/api/v1/projects/{project}/ai-audits", json=body)
    assert r.status_code == 422 and all("input" not in e for e in r.json()["detail"])
    assert provider == []


def test_request_size_limit(client, project, provider):
    r = client.post(
        f"/api/v1/projects/{project}/ai-audits",
        content=b" " * (3 * 1024 * 1024 + 1),
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 413 and provider == []


def test_ai_hourly_limit(client, project, provider):
    for _ in range(10):
        assert (
            client.post(
                f"/api/v1/projects/{project}/ai-audits",
                json={"kind": "code", "source": "x=1"},
            ).status_code
            == 201
        )
    assert (
        client.post(
            f"/api/v1/projects/{project}/ai-audits",
            json={"kind": "code", "source": "x=1"},
        ).status_code
        == 429
    )
    assert len(provider) == 10


def test_malformed_provider_envelope(client, project, provider, monkeypatch):
    async def request(payload, key):
        return httpx.Response(200, json={"choices": [None]})

    monkeypatch.setattr(ai, "_bounded_request", request)
    response = client.post(
        f"/api/v1/projects/{project}/ai-audits",
        json={"kind": "code", "source": "x=1"},
    )
    assert response.status_code == 502
    assert client.get(f"/api/v1/projects/{project}/audits").json()["total"] == 0


def test_basic_report_preserves_label_and_only_assesses_supported_categories(
    client, project
):
    response = client.post(
        f"/api/v1/projects/{project}/audits",
        json={"kind": "code", "source": "eval(input())", "input_label": "example.py"},
    )
    assert response.status_code == 201
    assert response.json()["input_label"] == "example.py"
    report = client.get(f"/api/v1/audits/{response.json()['id']}/report").json()
    assert report["category_scores"] == {"code_quality": 100, "security": 80}


def test_parallel_ai_request_is_rejected_before_provider_call(
    client, project, provider, db_url
):
    from app.database import make_engine
    from sqlalchemy import text
    from uuid import UUID

    user_id = UUID(client.get("/auth/me").json()["id"])
    engine = make_engine(db_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": user_id.int & ((1 << 63) - 1)},
            )
            response = client.post(
                f"/api/v1/projects/{project}/ai-audits",
                json={"kind": "code", "source": "x=1"},
            )
            assert response.status_code == 429
            assert response.json()["error"]["code"] == "analysis_running"
            assert provider == []
    finally:
        engine.dispose()
