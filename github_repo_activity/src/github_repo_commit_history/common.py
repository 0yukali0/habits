import pathlib
from dataclasses import dataclass
from datetime import datetime

import flyte

WORKSPACE_ROOT = pathlib.Path(__file__).parent.parent.parent
GRAPHQL_URL = "https://api.github.com/graphql"

commit_history_env = flyte.TaskEnvironment(
    name="github_repo_commit_history",
    resources=flyte.Resources(cpu="1", memory="512Mi"),
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_uv_project(
        pyproject_file=WORKSPACE_ROOT / "pyproject.toml",
        extra_args="--only-group github",
    )
    .with_code_bundle(),
    secrets=[flyte.Secret(key="GITHUB_TOKEN", as_env_var="GITHUB_TOKEN")],
)

HISTORY_QUERY = """
query($owner: String!, $name: String!, $ref: String!, $since: GitTimestamp!,
      $until: GitTimestamp!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    ref(qualifiedName: $ref) {
      target {
        ... on Commit {
          history(first: 100, since: $since, until: $until, after: $cursor) {
            pageInfo { hasNextPage endCursor }
            nodes {
              oid url messageHeadline committedDate additions deletions
              parents { totalCount }
              author { name user { login } }
            }
          }
        }
      }
    }
  }
}
"""

BASE_TEMPLATE = """
<style>
  .gra { font: 14px/1.5 system-ui, sans-serif; color: #1f2328; background: #fff; padding: 16px; }
  .gra h2 { margin: 0; font-size: 20px; }
  .gra .sub { color: #59636e; margin: 4px 0 16px; }
  .gra .scroll { overflow-x: auto; }
  .gra table { border-collapse: collapse; width: 100%; }
  .gra th, .gra td { padding: 6px 10px; border-bottom: 1px solid #d1d9e0; text-align: left; }
  .gra th { background: #f6f8fa; white-space: nowrap; }
  .gra .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .gra .add { color: #1a7f37; }
  .gra .del { color: #cf222e; }
  .gra .nowrap { white-space: nowrap; }
  .gra .bar { height: 10px; min-width: 2px; background: #0969da; border-radius: 2px; }
</style>
<div class="gra">
  <h2>{% block title %}{% endblock %}</h2>
  <p class="sub">{{ h.repo }} @ {{ h.branch }} · {{ h.since.strftime("%Y-%m-%d %H:%M") }} to
    {{ h.until.strftime("%Y-%m-%d %H:%M") }} UTC · {{ h.commits | length }} commits</p>
  {% if h.commits %}<div class="scroll"><table>{% block table %}{% endblock %}</table></div>
  {% else %}<p>No commits in this period.</p>{% endif %}
</div>
"""

COMMITS_TEMPLATE = """
{% extends "base" %}
{% block title %}Commit history{% endblock %}
{% block table %}
<tr><th>Date (UTC)</th><th>Contributor</th><th>Commit</th>
  <th class="num">Added</th><th class="num">Deleted</th><th class="num">Lines changed</th></tr>
{% for c in h.commits %}
<tr><td class="nowrap">{{ c.date.strftime("%Y-%m-%d %H:%M") }}</td>
  <td class="nowrap">{{ c.contributor }}</td>
  <td><a href="{{ c.url }}" target="_blank" rel="noopener">{{ c.sha[:8] }}</a> {{ c.message }}</td>
  <td class="num add">+{{ "{:,}".format(c.additions) }}</td>
  <td class="num del">-{{ "{:,}".format(c.deletions) }}</td>
  <td class="num">{{ "{:,}".format(c.changes) }}</td></tr>
{% endfor %}
{% endblock %}
"""


@dataclass
class Commit:
    sha: str
    url: str
    message: str
    contributor: str
    contributor_id: str
    date: datetime
    additions: int
    deletions: int

    @property
    def changes(self) -> int:
        return self.additions + self.deletions


@dataclass
class CommitHistory:
    repo: str
    branch: str
    since: datetime
    until: datetime
    commits: list[Commit]
