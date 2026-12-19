import flyte.report

from data_processing.common import ContributorStats, data_processing_env
from data_processing.utils import (
    contributor_stats,
    rank_by_code,
    rank_by_commits,
    render_code_ranking,
    render_weekly_ranking,
)
from github_repo_commit_history.common import CommitHistory


@data_processing_env.task(report=True)
async def rank_code_contribution(history: CommitHistory) -> list[ContributorStats]:
    """Rank contributors by total lines changed."""
    ranking = rank_by_code(contributor_stats(history))
    await flyte.report.replace.aio(render_code_ranking(history, ranking))
    return ranking


@data_processing_env.task(report=True)
async def rank_weekly_commits(history: CommitHistory) -> list[ContributorStats]:
    """Rank contributors by commits, with total lines changed and a weekly breakdown."""
    ranking = rank_by_commits(contributor_stats(history))
    await flyte.report.replace.aio(render_weekly_ranking(history, ranking))
    return ranking
