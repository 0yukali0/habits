from datetime import date, datetime, timedelta

from jinja2 import DictLoader, Environment, StrictUndefined

from data_processing.common import (
    CODE_RANKING_TEMPLATE,
    WEEKLY_RANKING_TEMPLATE,
    ContributorStats,
)
from github_repo_commit_history.common import BASE_TEMPLATE, CommitHistory

_templates = Environment(
    loader=DictLoader(
        {"base": BASE_TEMPLATE, "code": CODE_RANKING_TEMPLATE, "weekly": WEEKLY_RANKING_TEMPLATE}
    ),
    autoescape=True,
    undefined=StrictUndefined,
)


def monday_of(moment: datetime) -> date:
    return moment.date() - timedelta(days=moment.weekday())


def week_starts(history: CommitHistory) -> list[date]:
    """Mondays (UTC) of every week touched by the window, including empty weeks."""
    first, last = monday_of(history.since), monday_of(history.until)
    return [first + timedelta(weeks=i) for i in range((last - first).days // 7 + 1)]


def contributor_stats(history: CommitHistory) -> list[ContributorStats]:
    """Aggregate commits per contributor, in no particular ranking order."""
    weeks = week_starts(history)
    grouped: dict[str, ContributorStats] = {}
    for commit in history.commits:
        stats = grouped.setdefault(
            commit.contributor_id,
            ContributorStats(commit.contributor, 0, 0, 0, [0] * len(weeks)),
        )
        stats.commits += 1
        stats.additions += commit.additions
        stats.deletions += commit.deletions
        stats.weekly_commits[(monday_of(commit.date) - weeks[0]).days // 7] += 1
    return list(grouped.values())


def rank_by_code(stats: list[ContributorStats]) -> list[ContributorStats]:
    return sorted(stats, key=lambda s: (-s.changes, -s.commits, s.contributor.lower()))


def rank_by_commits(stats: list[ContributorStats]) -> list[ContributorStats]:
    return sorted(stats, key=lambda s: (-s.commits, -s.changes, s.contributor.lower()))


def render_code_ranking(history: CommitHistory, ranking: list[ContributorStats]) -> str:
    peak = max((s.changes for s in ranking), default=0) or 1
    return _templates.get_template("code").render(h=history, ranking=ranking, peak=peak)


def render_weekly_ranking(history: CommitHistory, ranking: list[ContributorStats]) -> str:
    peak = max((n for s in ranking for n in s.weekly_commits), default=0) or 1
    return _templates.get_template("weekly").render(
        h=history, ranking=ranking, weeks=week_starts(history), peak=peak
    )
