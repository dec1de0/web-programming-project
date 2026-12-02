"""Read pinned GitHub files and publish approved changes through the Git Data API."""

import base64
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx

from app.errors import DomainError, RateLimited, ResourceConflict, UpstreamError
from app.schemas.autofix import MAX_FILE, MAX_SOURCE

REPOSITORY_URL = re.compile(
    r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,100})/?",
    re.IGNORECASE | re.ASCII,
)
EXTENSIONS = {
    ".py",
    ".js",
    ".mjs",
    ".ts",
    ".jsx",
    ".tsx",
    ".html",
    ".css",
    ".java",
    ".json",
}
SECRET = re.compile(
    r"-----BEGIN [^-\r\n]*PRIVATE KEY-----|github_pat_[\w]+|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{20,}|[a-z]+://[^\s/]+:[^\s@/]+@"
    r"|\b[\w.-]*(?:password|passwd|secret|api[-_]?key|access[-_]?token|database[-_]?url)"
    r"""[\w.-]*["']?\s*[:=]\s*["'][^"'\n]{4,}["']""",
    re.IGNORECASE,
)


def repository_name(url):
    match = REPOSITORY_URL.fullmatch(url.strip())
    if not match:
        raise DomainError(
            "Enter an HTTPS GitHub repository URL such as https://github.com/owner/repo."
        )
    owner, name = match.groups()
    name = name.removesuffix(".git")
    if not name or name in {".", ".."}:
        raise DomainError("Enter a valid GitHub repository name.")
    return f"{owner}/{name}"


def skip_reason(entry):
    parts = entry["path"].lower().split("/")
    name = parts[-1]
    if any(part in {"", ".", ".."} for part in parts) or "\\" in entry["path"]:
        return "Invalid path"
    if any(
        p.startswith(".")
        or p
        in {
            "node_modules",
            "venv",
            "env",
            "virtualenv",
            "dist",
            "build",
            "target",
            "out",
            "__pycache__",
            "coverage",
            "vendor",
            "secrets",
            "credentials",
            "workflows",
        }
        for p in parts[:-1]
    ):
        return "Excluded directory"
    if name.startswith(".") or re.search(
        r"credential|secret|private[-_]?key|service[-_]?account|lock|\.min\.|\.bundle\.|\.generated\.|^vite\.config\.|^vercel\.|^netlify\.|^render\.|^docker",
        name,
    ):
        return "Sensitive, generated or deployment file"
    if (
        entry.get("mode") not in {"100644", "100755"}
        or PurePosixPath(name).suffix not in EXTENSIONS
    ):
        return "Unsupported file type"
    if not 0 < entry.get("size", 0) <= MAX_FILE:
        return f"File must be between 1 and {MAX_FILE:,} bytes"
    return None


def request(token, method, path, *, missing=False, **kwargs):
    try:
        with httpx.Client(
            base_url="https://api.github.com", timeout=5, trust_env=False
        ) as client:
            response = client.request(
                method,
                path,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                **kwargs,
            )
    except (httpx.HTTPError, UnicodeError):
        raise UpstreamError("GitHub is temporarily unreachable. Try again.") from None
    if response.status_code == 401:
        raise DomainError(
            "GitHub token is invalid or expired.", code="github_token_invalid"
        )
    if (
        response.status_code == 429
        or response.headers.get("x-ratelimit-remaining") == "0"
    ):
        raise RateLimited("GitHub API limit reached. Try again later.")
    if response.status_code == 404 and missing:
        return None
    if response.status_code in {403, 404}:
        raise DomainError(
            "GitHub denied access. Check repository selection, organization approval and token permissions.",
            code="github_access_denied",
        )
    if not response.is_success:
        raise UpstreamError(
            "GitHub rejected this operation. Check repository rules and token permissions."
        )
    try:
        return response.json()
    except ValueError:
        raise UpstreamError("GitHub returned an invalid response.") from None


def access(url, token):
    repo = repository_name(url)
    if not re.fullmatch(r"github_pat_[A-Za-z0-9_]+", token):
        raise DomainError("Enter a GitHub fine-grained personal access token.")
    request(token, "GET", "/user")
    root = f"/repos/{repo}"
    metadata = request(token, "GET", root)
    if not metadata.get("permissions", {}).get("push") or metadata.get("archived"):
        raise DomainError(
            "Your GitHub account needs write access to an active repository.",
            code="github_access_denied",
        )
    branch = metadata["default_branch"]
    if any(token in item or SECRET.search(item) for item in (repo, branch)):
        raise DomainError("Repository metadata appears to contain a credential.")
    head = branch_head(token, root, branch)
    request(token, "GET", f"{root}/pulls", params={"per_page": 1})
    return {
        "repository": repo,
        "id": metadata["id"],
        "owner": metadata["owner"]["login"],
        "name": metadata["name"],
        "branch": branch,
        "commit": head,
    }


def branch_head(token, root, branch, *, missing=False):
    ref = request(
        token, "GET", f"{root}/git/ref/heads/{quote(branch, safe='/')}", missing=missing
    )
    return ref["object"]["sha"] if ref else None


def tree(token, repo):
    root = f"/repos/{repo['repository']}"
    commit = request(token, "GET", f"{root}/git/commits/{repo['commit']}")
    base_tree = commit["tree"]["sha"]
    listing = request(
        token, "GET", f"{root}/git/trees/{base_tree}", params={"recursive": 1}
    )
    entries = [entry for entry in listing["tree"] if entry["type"] != "tree"]
    if any(token in entry["path"] or SECRET.search(entry["path"]) for entry in entries):
        raise DomainError("A repository path appears to contain a credential.")
    if listing.get("truncated") or len(entries) > 3000:
        raise DomainError(
            "This repository tree is too large. Use a smaller repository."
        )
    return root, base_tree, entries


def inspect_files(token, root, entries, selected):
    eligible = {entry["path"]: entry for entry in entries if not skip_reason(entry)}
    if not set(selected) <= eligible.keys() or len(set(selected)) != len(selected):
        raise DomainError(
            "Select distinct supported files from the current repository tree."
        )
    limit = min(MAX_SOURCE, int(os.getenv("BITRATE_SOURCE_LIMIT", str(MAX_SOURCE))))
    if sum(eligible[path]["size"] for path in selected) > limit:
        raise DomainError(f"Select files totaling up to {limit:,} UTF-8 bytes.")

    def read(path):
        entry = eligible[path]
        blob = request(token, "GET", f"{root}/git/blobs/{entry['sha']}")
        try:
            if blob["encoding"] != "base64":
                raise ValueError()
            raw = base64.b64decode("".join(blob["content"].split()), validate=True)
            source = raw.decode("utf-8")
            if len(raw) != entry["size"] or "\x00" in source or not source.strip():
                raise ValueError()
        except (ValueError, KeyError):
            return path, None, "File is not supported UTF-8 source"
        if token in source or SECRET.search(source):
            raise DomainError(
                "A selected file may contain credentials. Deselect sensitive files and try again.",
                code="sensitive_source",
            )
        return path, {"content": source, "mode": entry["mode"]}, None

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(read, selected))
    sources = {path: source for path, source, _ in results if source}
    skipped = {
        entry["path"]: skip_reason(entry) or "Not selected"
        for entry in entries
        if entry["path"] not in selected
    }
    skipped.update({path: reason for path, _, reason in results if reason})
    return sources, skipped


def publish(token, repo, branch, base_tree, changes):
    root = f"/repos/{repo['repository']}"
    existing = branch_head(token, root, branch, missing=True)
    if branch_head(token, root, repo["branch"]) != repo["commit"]:
        notice = f" An earlier attempt created branch {branch}." if existing else ""
        raise ResourceConflict(
            "The reviewed branch has advanced. Refresh the analysis." + notice,
            code="stale_repository",
        )
    # Tree creation is content-addressed, so a retry computes the exact same tree.
    updated = request(
        token,
        "POST",
        f"{root}/git/trees",
        json={
            "base_tree": base_tree,
            "tree": [
                {
                    "path": c["path"],
                    "mode": c["mode"],
                    "type": "blob",
                    "content": c["content"],
                }
                for c in changes
            ],
        },
    )["sha"]
    if existing:
        commit = request(token, "GET", f"{root}/git/commits/{existing}")
        if commit["tree"]["sha"] != updated or [
            parent["sha"] for parent in commit["parents"]
        ] != [repo["commit"]]:
            raise ResourceConflict(
                f"Branch {branch} already exists with different changes. Start a new review."
            )
    else:
        commit = request(
            token,
            "POST",
            f"{root}/git/commits",
            json={
                "message": "Apply approved BitRate fixes",
                "tree": updated,
                "parents": [repo["commit"]],
            },
        )["sha"]
        if branch_head(token, root, repo["branch"]) != repo["commit"]:
            raise ResourceConflict(
                "The reviewed branch has advanced. Refresh the analysis.",
                code="stale_repository",
            )
        try:
            request(
                token,
                "POST",
                f"{root}/git/refs",
                json={"ref": f"refs/heads/{branch}", "sha": commit},
            )
        except UpstreamError:
            raise UpstreamError(
                f"GitHub did not confirm branch {branch}. Retry with the same selection."
            ) from None
    try:
        prs = request(
            token,
            "GET",
            f"{root}/pulls",
            params={
                "state": "all",
                "head": f"{repo['owner']}:{branch}",
                "base": repo["branch"],
                "per_page": 100,
            },
        )
        if prs:
            return prs[0]["number"]
        if branch_head(token, root, repo["branch"]) != repo["commit"]:
            raise ResourceConflict(
                f"The reviewed branch has advanced. Branch {branch} exists. Refresh the analysis.",
                code="stale_repository",
            )
        body = "\n".join(
            f"- `{c['path']}` — {c['explanation']} {c['benefit']} Validation: {c['validation']}."
            for c in changes
        )
        return request(
            token,
            "POST",
            f"{root}/pulls",
            json={
                "title": "BitRate AutoFix",
                "head": branch,
                "base": repo["branch"],
                "body": f"Human-approved changes from review of `{repo['commit']}`.\n\n{body}\n\n"
                "Source was not executed. Run the project tests and review the changes before merging.",
            },
        )["number"]
    except ResourceConflict:
        raise
    except (DomainError, KeyError, TypeError):
        raise UpstreamError(
            f"Branch {branch} exists. GitHub did not confirm PR creation. Check Pull requests write "
            "permission and retry with the same selection.",
            code="pr_creation_pending",
        ) from None
