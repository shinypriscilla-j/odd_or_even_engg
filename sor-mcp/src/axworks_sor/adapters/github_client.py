"""Minimal GitHub API client (REST + GraphQL) over stdlib urllib — no extra deps."""
import json
import urllib.error
import urllib.request

API = "https://api.github.com"


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, token: str):
        if not token:
            raise GitHubError("GitHub token required (set GITHUB_TOKEN)")
        self._token = token

    def _request(self, method: str, url: str, body=None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", f"Bearer {self._token}")
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req) as resp:
                raw = resp.read().decode()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raise GitHubError(f"{method} {url} -> {e.code}: {e.read().decode()[:300]}") from e
        except urllib.error.URLError as e:
            raise GitHubError(f"{method} {url} -> {e}") from e

    def rest(self, method: str, path: str, body=None) -> dict:
        return self._request(method, API + path, body)

    def graphql(self, query: str, variables: dict | None = None) -> dict:
        out = self._request("POST", API + "/graphql", {"query": query, "variables": variables or {}})
        if out.get("errors"):
            raise GitHubError(f"graphql: {out['errors']}")
        return out.get("data", {})
