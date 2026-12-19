import asyncio

import flyte

from data_processing.common import ContributorStats, data_processing_env
from data_processing.tasks import rank_code_contribution, rank_weekly_commits
from github_repo_commit_history.common import commit_history_env
from github_repo_commit_history.tasks import query_commit_history

env = flyte.TaskEnvironment(
    name="github_repo_activity",
    resources=flyte.Resources(cpu="1", memory="512Mi"),
    image=commit_history_env.image,
    depends_on=[commit_history_env, data_processing_env],
)


@env.task
async def github_repo_activity(
    repo_url: str, branch: str, days: int
) -> tuple[list[ContributorStats], list[ContributorStats]]:
    """Return the contributor rankings by lines changed and by commits."""
    history = await query_commit_history(repo_url=repo_url, branch=branch, days=days)
    by_code, by_commits = await asyncio.gather(
        rank_code_contribution(history=history),
        rank_weekly_commits(history=history),
    )
    return by_code, by_commits
