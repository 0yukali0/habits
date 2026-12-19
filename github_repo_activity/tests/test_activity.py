import asyncio
import json
from datetime import UTC, date, datetime

import httpx
import pytest

from data_processing.utils import (
    contributor_stats,
    rank_by_code,
    rank_by_commits,
    render_code_ranking,
    render_weekly_ranking,
    week_starts,
)
from github_repo_commit_history.common import Commit, CommitHistory
from github_repo_commit_history.utils import fetch_commits, parse_repo_url, render_commits

SINCE = datetime(2026, 12, 2, tzinfo=UTC)
UNTIL = datetime(2026, 12, 16, tzinfo=UTC)


def commit(name, day, additions, deletions=0, key=None):
    when = datetime(2026, 12, day, tzinfo=UTC)
    key = key or name
    return Commit("a" * 40, "https://x/c", "msg", name, key, when, additions, deletions)


def history(*commits):
    return CommitHistory("https://github.com/o/r", "main", SINCE, UNTIL, list(commits))


def node(oid, parents=1, login="Ann"):
    return {
        "oid": oid,
        "url": f"https://x/{oid}",
        "messageHeadline": "m",
        "committedDate": "2026-12-07T01:00:00+08:00",
        "additions": 3,
        "deletions": 1,
        "parents": {"totalCount": parents},
        "author": {"name": "Ann L", "user": {"login": login} if login else None},
    }


def fetch(handler):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await fetch_commits(client, "https://github.com/o/r", "main", SINCE, UNTIL, "t")

    return asyncio.run(go())


@pytest.mark.parametrize("suffix", ["", ".git", "/"])
def test_parse_repo_url(suffix):
    assert parse_repo_url("https://github.com/owner/repo" + suffix) == ("owner", "repo")


@pytest.mark.parametrize("url", ["https://evil.com/a/b", "https://github.com/a", "git@x:a/b"])
def test_parse_repo_url_rejects(url):
    with pytest.raises(ValueError):
        parse_repo_url(url)


def test_fetch_paginates_and_skips_merges():
    pages = {
        None: ([node("1"), node("2", parents=2)], True),
        "next": ([node("3", login=None)], False),
    }

    def handler(request):
        nodes, more = pages[json.loads(request.content)["variables"]["cursor"]]
        page = {"pageInfo": {"hasNextPage": more, "endCursor": "next"}, "nodes": nodes}
        return httpx.Response(
            200, json={"data": {"repository": {"ref": {"target": {"history": page}}}}}
        )

    commits = fetch(handler)
    assert [c.sha for c in commits] == ["1", "3"]
    assert [c.contributor_id for c in commits] == ["login:ann", "name:ann l"]
    assert commits[0].date == datetime(2026, 12, 6, 17, tzinfo=UTC)


def test_fetch_errors():
    with pytest.raises(ValueError, match="does not exist"):
        fetch(lambda r: httpx.Response(200, json={"data": {"repository": {"ref": None}}}))
    with pytest.raises(RuntimeError, match="rate limit"):
        fetch(lambda r: httpx.Response(200, json={"errors": [{"message": "rate limit"}]}))


def test_rankings_and_weeks():
    h = history(
        commit("Ann", 2, 1), commit("ann l", 15, 1, key="Ann"), commit("Bob", 8, 50, deletions=9)
    )
    assert week_starts(h) == [date(2026, 11, 30), date(2026, 12, 7), date(2026, 12, 14)]
    stats = contributor_stats(h)
    assert [(s.contributor, s.changes) for s in rank_by_code(stats)] == [("Bob", 59), ("Ann", 2)]
    assert [(s.contributor, s.weekly_commits) for s in rank_by_commits(stats)] == [
        ("Ann", [1, 0, 1]),
        ("Bob", [0, 1, 0]),
    ]


def test_reports_escape_and_handle_empty():
    h = history(commit("<script>x</script>", 8, 0))
    stats = contributor_stats(h)
    for html in (render_commits(h), render_code_ranking(h, stats), render_weekly_ranking(h, stats)):
        assert "<script>" not in html and "&lt;script&gt;" in html
    assert "No commits" in render_weekly_ranking(history(), [])
