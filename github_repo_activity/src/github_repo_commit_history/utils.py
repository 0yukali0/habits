import re
from datetime import UTC, datetime

import httpx
from jinja2 import DictLoader, Environment, StrictUndefined

from github_repo_commit_history.common import (
    BASE_TEMPLATE,
    COMMITS_TEMPLATE,
    GRAPHQL_URL,
    HISTORY_QUERY,
    Commit,
    CommitHistory,
)

_templates = Environment(
    loader=DictLoader({"base": BASE_TEMPLATE, "commits": COMMITS_TEMPLATE}),
    autoescape=True,
    undefined=StrictUndefined,
)


def parse_repo_url(url: str) -> tuple[str, str]:
    """Return (owner, name) for a GitHub URL, with or without a `.git` suffix."""
    match = re.fullmatch(r"https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?", url.strip())
    if not match:
        raise ValueError(f"Expected https://github.com/<owner>/<repo>, got {url!r}")
    return match[1], match[2]


def parse_commit(node: dict) -> Commit:
    author = node["author"] or {}
    name = author.get("name") or "unknown"
    login = (author.get("user") or {}).get("login")
    return Commit(
        sha=node["oid"],
        url=node["url"],
        message=node["messageHeadline"],
        contributor=name,
        contributor_id=f"login:{login.lower()}" if login else f"name:{name.lower()}",
        date=datetime.fromisoformat(node["committedDate"]).astimezone(UTC),
        additions=node["additions"],
        deletions=node["deletions"],
    )


async def fetch_commits(
    client: httpx.AsyncClient,
    repo_url: str,
    branch: str,
    since: datetime,
    until: datetime,
    token: str,
) -> list[Commit]:
    """Return the branch's non-merge commits in the window, newest first."""
    owner, name = parse_repo_url(repo_url)
    variables = {
        "owner": owner,
        "name": name,
        "ref": f"refs/heads/{branch}",
        "since": since.isoformat(),
        "until": until.isoformat(),
        "cursor": None,
    }
    commits: list[Commit] = []
    while True:
        response = await client.post(
            GRAPHQL_URL,
            json={"query": HISTORY_QUERY, "variables": variables},
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        body = response.json()
        if body.get("errors"):
            raise RuntimeError("GitHub API: " + "; ".join(e["message"] for e in body["errors"]))
        ref = body["data"]["repository"]["ref"]
        if ref is None:
            raise ValueError(f"Branch {branch!r} does not exist in {owner}/{name}")
        history = ref["target"]["history"]
        commits += [parse_commit(n) for n in history["nodes"] if n["parents"]["totalCount"] <= 1]
        if not history["pageInfo"]["hasNextPage"]:
            return commits
        variables["cursor"] = history["pageInfo"]["endCursor"]


def render_commits(history: CommitHistory) -> str:
    return _templates.get_template("commits").render(h=history)
