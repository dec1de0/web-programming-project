import asyncio
import base64
import json
from uuid import uuid4

import httpx
import pytest

from app.errors import DomainError
from app.services import ai, github, website

TOKEN = "github_pat_mock_fixture_only_not_a_real_pat"
BASE = "a" * 40
REPO = "https://github.com/example/disposable"
SOURCE = {"app.py": "value = 1\n", "main.css": "h1 { color: red; }\n"}
FINDINGS = [
    {
        "path": path,
        "line": 1,
        "category": "code_quality",
        "severity": "low",
        "description": "Example issue",
        "explanation": "Example impact",
        "recommendation": "Change the value.",
    }
    for path in SOURCE
]
CHANGES = [
    {
        "path": path,
        "content": source.replace("1", "2").replace("red", "blue"),
        "explanation": "Updates the value.",
        "benefit": "Makes the intent explicit.",
        "finding_ids": [index],
    }
    for index, (path, source) in enumerate(SOURCE.items(), 1)
]


@pytest.fixture
def mock_github(monkeypatch):
    state = {"writes": [], "head": BASE, "branch": None, "pr": False, "fail_pr": False}

    def handle(req):
        path = req.url.path.removeprefix("/repos/example/disposable")
        assert req.url.host == "api.github.com"
        assert req.headers["authorization"] == f"Bearer {TOKEN}"

        def response(body, status=200):
            return httpx.Response(status, json=body)

        if req.method == "POST":
            payload = json.loads(req.content)
            state["writes"].append((path, payload))
            if path == "/git/trees":
                state["tree"] = payload
                return response({"sha": "updated"})
            if path == "/git/commits":
                return response({"sha": "fix"})
            if path == "/git/refs":
                state["branch"] = payload["ref"].removeprefix("refs/heads/")
                return response({})
            if path == "/pulls":
                if state["fail_pr"]:
                    return response({}, 403)
                state["pr"] = True
                return response({"number": 7}, 201)
        if path == "/user":
            return response({}, state.get("token_status", 200))
        if path == "":
            return response(
                {
                    "id": 13,
                    "owner": {"login": "example"},
                    "name": "disposable",
                    "default_branch": "main",
                    "permissions": {"push": True},
                }
            )
        if path == "/git/ref/heads/main":
            return response({"object": {"sha": state["head"]}})
        if path.startswith("/git/ref/heads/bitrate/"):
            return (
                response({"object": {"sha": "fix"}})
                if state["branch"]
                else response({}, 404)
            )
        if path == f"/git/commits/{BASE}":
            return response({"tree": {"sha": "base-tree"}})
        if path == "/git/commits/fix":
            return response({"tree": {"sha": "updated"}, "parents": [{"sha": BASE}]})
        if path == "/git/trees/base-tree":
            return response(
                {
                    "tree": [
                        {
                            "path": p,
                            "type": "blob",
                            "mode": "100644",
                            "sha": p,
                            "size": len(s.encode()),
                        }
                        for p, s in SOURCE.items()
                    ]
                    + [
                        {
                            "path": ".github/workflows/publish.js",
                            "type": "blob",
                            "mode": "100644",
                            "size": 10,
                        }
                    ]
                }
            )
        if path.startswith("/git/blobs/"):
            source = SOURCE[path.removeprefix("/git/blobs/")]
            return response(
                {
                    "encoding": "base64",
                    "content": base64.b64encode(source.encode()).decode(),
                }
            )
        if path == "/pulls":
            return response(
                [{"number": 7}] if state["pr"] and "head" in req.url.params else [],
                state.get("pull_status", 200),
            )
        raise AssertionError((req.method, path))

    client = httpx.Client
    monkeypatch.setattr(
        github.httpx,
        "Client",
        lambda **kwargs: client(transport=httpx.MockTransport(handle), **kwargs),
    )
    return state


@pytest.fixture
def mock_ai(monkeypatch):
    state = {"responses": []}

    async def completion(payload, key):
        assert TOKEN not in json.dumps(payload)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(state["responses"].pop(0))},
                    }
                ]
            },
        )

    monkeypatch.setenv("DEEPSEEK_API_KEY", "synthetic-test-fixture")
    monkeypatch.setattr(ai, "_request", completion)
    return state["responses"]


def create_review(client, mock_ai):
    project = client.post(
        "/api/v1/projects", json={"name": "Disposable review fixture"}
    ).json()
    connection = client.post(
        "/api/v1/github/connect", json={"repository_url": REPO, "token": TOKEN}
    )
    assert connection.status_code == 200, connection.text
    assert TOKEN not in connection.text
    invalid = client.post(
        "/api/v1/github/connect",
        json={"repository_url": REPO, "token": TOKEN, TOKEN: "unexpected field name"},
    )
    assert invalid.status_code == 422 and TOKEN not in invalid.text
    assert connection.json()["files"][2]["reason"]
    mock_ai.append({"findings": FINDINGS})
    report = client.post(
        f"/api/v1/projects/{project['id']}/repository-review",
        json={
            "repository_url": REPO,
            "token": TOKEN,
            "commit": BASE,
            "paths": list(SOURCE),
            "focus": "full",
            "share_source": True,
        },
    )
    assert report.status_code == 201, report.text
    assert TOKEN not in report.text
    assert report.json()["score"] == 4.5
    assert set(report.json()["inspected"]) == set(SOURCE)
    assert ".github/workflows/publish.js" in report.json()["skipped"]
    return f"/api/v1/reviews/{report.json()['id']}"


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/team/repo",
        "https://github.com.evil.test/x/y",
        "https://github.com/team/repo/actions",
        "https://github.com/team/repo?token=secret",
    ],
)
def test_invalid_repository_url(url):
    with pytest.raises(DomainError):
        github.repository_name(url)


@pytest.mark.parametrize(
    "status, field, code",
    [
        (401, "token_status", "github_token_invalid"),
        (403, "pull_status", "github_access_denied"),
    ],
)
def test_github_access_errors(mock_github, status, field, code):
    mock_github[field] = status
    with pytest.raises(DomainError) as error:
        github.access(REPO, TOKEN)
    assert error.value.code == code
    assert TOKEN not in str(error.value)


@pytest.mark.parametrize(
    "path, mode",
    [
        (".env.json", "100644"),
        ("node_modules/x.js", "100644"),
        (".github/workflows/x.js", "100644"),
        (".venv/lib/x.py", "100644"),
        ("dist/x.js", "100644"),
        ("package-lock.json", "100644"),
        ("assets/a.png", "100644"),
        ("secrets/config.json", "100644"),
        ("linked.py", "120000"),
    ],
)
def test_repository_filter(path, mode):
    assert github.skip_reason({"path": path, "mode": mode, "size": 500})


def test_probable_secret_is_rejected_before_ai(mock_github, monkeypatch):
    monkeypatch.setitem(SOURCE, "app.py", 'password = "example-test-value"\n')
    repo = github.access(REPO, TOKEN)
    root, _, entries = github.tree(TOKEN, repo)
    with pytest.raises(DomainError) as error:
        github.inspect_files(TOKEN, root, entries, ["app.py"])
    assert error.value.code == "sensitive_source"
    assert "example-test-value" not in str(error.value)


def test_repository_review_and_approved_publish(client, mock_github, mock_ai):
    review = create_review(client, mock_ai)
    mock_ai.extend(
        [
            {"changes": [{"path": "app.py"}]},
            {"changes": [{**CHANGES[0], "path": "other.py"}]},
            {"changes": [{**CHANGES[0], "content": "def broken(:\n"}]},
            {"changes": CHANGES},
        ]
    )
    for _ in range(3):
        invalid = client.post(review + "/generate-fixes", json={"finding_ids": [1, 2]})
        assert invalid.status_code == 502
    response = client.post(review + "/generate-fixes", json={"finding_ids": [1, 2]})
    assert response.status_code == 201, response.text
    proposal = response.json()
    assert proposal["changes"][0]["before"] == SOURCE["app.py"]
    assert "+value = 2\n" in proposal["changes"][0]["diff"]
    assert "Python syntax parsed" in proposal["changes"][0]["validation"]
    payload = {"token": TOKEN, "proposal_id": proposal["id"], "paths": ["app.py"]}
    for value in ({}, {"approved": False}, {"approved": 1}):
        rejected = client.post(review + "/publish", json={**payload, **value})
        assert rejected.status_code == 422 and TOKEN not in rejected.text
    assert not mock_github["writes"]

    payload["approved"] = True
    mock_github["head"] = "b" * 40
    assert client.post(review + "/publish", json=payload).status_code == 409
    assert not mock_github["writes"]
    mock_github.update(head=BASE, fail_pr=True)
    failure = client.post(review + "/publish", json=payload)
    assert failure.status_code == 502
    assert mock_github["branch"] in failure.text

    mock_github["fail_pr"] = False
    published = client.post(review + "/publish", json=payload)
    assert published.status_code == 200, published.text
    assert published.json()["url"] == REPO + "/pull/7"
    assert mock_github["tree"]["tree"] == [
        {"path": "app.py", "mode": "100644", "type": "blob", "content": "value = 2\n"}
    ]
    assert [path for path, _ in mock_github["writes"]].count("/git/refs") == 1
    writes = list(mock_github["writes"])
    assert client.post(review + "/publish", json=payload).json() == published.json()
    assert (
        client.post(
            review + "/publish", json={**payload, "paths": ["main.css"]}
        ).status_code
        == 409
    )
    assert mock_github["writes"] == writes


def test_review_authentication_and_ownership(client, mock_github, mock_ai):
    review = create_review(client, mock_ai)
    client.headers.pop("Authorization")
    assert client.get(review).status_code == 401
    assert (
        client.post(
            "/api/v1/github/connect", json={"repository_url": REPO, "token": TOKEN}
        ).status_code
        == 401
    )
    other = {"username": "other", "password": "test-password-other"}
    assert client.post("/auth/register", json=other).status_code == 201
    token = client.post("/auth/login", json=other).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    assert client.get(review).status_code == 404
    assert (
        client.post(review + "/generate-fixes", json={"finding_ids": [1]}).status_code
        == 404
    )
    assert (
        client.post(
            review + "/publish",
            json={
                "token": TOKEN,
                "proposal_id": str(uuid4()),
                "approved": True,
                "paths": ["app.py"],
            },
        ).status_code
        == 404
    )
    assert not mock_github["writes"]


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/",
        "http://169.254.169.254/",
        "http://0x7f000001/",
        "http://[::1]/",
        "https://public.example.com:8080/",
        "file:///etc/passwd",
        "https://public.example.com@internal.example.com/",
        "https://public.example.com/?secret=sample",
    ],
)
def test_unsafe_website_urls(url):
    with pytest.raises(DomainError):
        website.normalize_url(url)


def test_private_dns_blocks_capture(monkeypatch):
    async def private_ip(*args, **kwargs):
        return [(None, None, None, None, ("127.0.0.1", 0))]

    async def check():
        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", private_ip)
        with pytest.raises(DomainError):
            await website.validate_dns("rebound.example.com")

    asyncio.run(check())


def test_live_review_and_repository_link(client, monkeypatch, mock_ai, mock_github):
    project = client.post(
        "/api/v1/projects", json={"name": "Visual test project"}
    ).json()
    path = f"/api/v1/projects/{project['id']}/website-review"
    body = {"urls": ["https://example.com/"], "share_capture": True}
    monkeypatch.delenv("BROWSERLESS_PUBLIC_EGRESS_VERIFIED", raising=False)
    assert client.post(path, json=body).status_code == 503
    assert (
        client.post(
            path, json={**body, "urls": ["https://example.com/", "https://other.com/"]}
        ).status_code
        == 422
    )

    async def captures(urls, key, host):
        assert [str(url) for url in urls] == body["urls"]
        return [
            {
                "viewport": name,
                "page_height": 900,
                "scroll_width": width,
                "elements": [],
                "screenshots": ["data:image/jpeg;base64,mock"],
            }
            for name, (width, _) in website.VIEWPORTS.items()
        ]

    monkeypatch.setenv("BROWSERLESS_PUBLIC_EGRESS_VERIFIED", "true")
    monkeypatch.setenv("BROWSERLESS_API_KEY", "synthetic-browserless-fixture")
    monkeypatch.setattr(website, "capture_pages", captures)
    mock_ai.append(
        {
            "summary": "Captured two viewports.",
            "findings": [
                {
                    "page": 1,
                    "viewport": "mobile",
                    "section": "Navigation",
                    "why": "Controls need space.",
                    "severity": "medium",
                    "category": "usability",
                    "description": "Tight navigation",
                    "recommendation": "Add spacing.",
                }
            ],
        }
    )
    visual = client.post(path, json=body)
    assert visual.status_code == 201, visual.text
    assert visual.json()["score"] == 4.5
    visual_id = visual.json()["id"]
    assert client.get(f"/api/v1/website-reviews/{visual_id}").json() == visual.json()
    repo_body = {
        "repository_url": REPO,
        "token": TOKEN,
        "commit": BASE,
        "paths": list(SOURCE),
        "focus": "design",
        "share_source": True,
        "website_review_id": visual_id,
    }
    repo_path = f"/api/v1/projects/{project['id']}/repository-review"
    assert client.post(repo_path, json=repo_body).status_code == 422
    mock_ai.append({"findings": FINDINGS})
    linked = client.post(
        repo_path, json={**repo_body, "confirm_website_repository": True}
    )
    assert linked.status_code == 201, linked.text
    assert linked.json()["website_review_id"] == visual_id
