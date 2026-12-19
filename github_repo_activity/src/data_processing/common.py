import pathlib
from dataclasses import dataclass

import flyte

WORKSPACE_ROOT = pathlib.Path(__file__).parent.parent.parent

data_processing_env = flyte.TaskEnvironment(
    name="data_processing",
    resources=flyte.Resources(cpu="1", memory="512Mi"),
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_uv_project(
        pyproject_file=WORKSPACE_ROOT / "pyproject.toml",
        extra_args="--only-group report",
    )
    .with_code_bundle(),
)

CODE_RANKING_TEMPLATE = """
{% extends "base" %}
{% block title %}Contributor ranking by lines changed{% endblock %}
{% block table %}
<tr><th class="num">Rank</th><th>Contributor</th><th class="num">Commits</th>
  <th class="num">Added</th><th class="num">Deleted</th><th class="num">Lines changed</th>
  <th style="width:30%"></th></tr>
{% for s in ranking %}
<tr><td class="num">{{ loop.index }}</td><td class="nowrap">{{ s.contributor }}</td>
  <td class="num">{{ s.commits }}</td>
  <td class="num add">+{{ "{:,}".format(s.additions) }}</td>
  <td class="num del">-{{ "{:,}".format(s.deletions) }}</td>
  <td class="num">{{ "{:,}".format(s.changes) }}</td>
  <td><div class="bar" style="width:{{ (100 * s.changes / peak) | round(1) }}%"></div></td></tr>
{% endfor %}
{% endblock %}
"""

WEEKLY_RANKING_TEMPLATE = """
{% extends "base" %}
{% block title %}Contributor ranking by weekly commits{% endblock %}
{% block table %}
<tr><th class="num">Rank</th><th>Contributor</th><th class="num">Commits</th>
  <th class="num">Lines changed</th>
  {% for w in weeks %}<th class="num" title="Week starting {{ w }}">{{ w.strftime("%m/%d") }}</th>
  {% endfor %}</tr>
{% for s in ranking %}
<tr><td class="num">{{ loop.index }}</td><td class="nowrap">{{ s.contributor }}</td>
  <td class="num">{{ s.commits }}</td><td class="num">{{ "{:,}".format(s.changes) }}</td>
  {% for n in s.weekly_commits %}
  <td class="num" style="background:rgba(9,105,218,{{ (0.45 * n / peak) | round(2) }})">{{ n }}</td>
  {% endfor %}</tr>
{% endfor %}
{% endblock %}
"""


@dataclass
class ContributorStats:
    contributor: str
    commits: int
    additions: int
    deletions: int
    weekly_commits: list[int]

    @property
    def changes(self) -> int:
        return self.additions + self.deletions
