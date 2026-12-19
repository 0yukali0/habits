import os
from datetime import UTC, datetime, timedelta

import flyte.report
import httpx

from github_repo_commit_history.common import CommitHistory, commit_history_env
from github_repo_commit_history.utils import fetch_commits, render_commits


@commit_history_env.task(report=True, retries=2)
async def query_commit_history(repo_url: str, branch: str, days: int) -> CommitHistory:
    """Fetch the last `days` days of commits and report them as a table."""
    if days < 1:
        raise ValueError(f"days must be at least 1, got {days}")
    until = datetime.now(UTC).replace(microsecond=0)
    since = until - timedelta(days=days)
    async with httpx.AsyncClient(timeout=60) as client:
        commits = await fetch_commits(
            client, repo_url, branch, since, until, token=os.environ["GITHUB_TOKEN"]
        )
    history = CommitHistory(repo_url, branch, since, until, commits)
    await flyte.report.replace.aio(render_commits(history))
    return history
