import pathlib
from dataclasses import dataclass

import flyte

WORKSPACE_ROOT = pathlib.Path(__file__).parent.parent.parent

findings_env = flyte.TaskEnvironment(
    name="zap_findings",
    resources=flyte.Resources(cpu="1", memory="512Mi"),
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_uv_project(
        pyproject_file=WORKSPACE_ROOT / "pyproject.toml",
        extra_args="--only-group report",
    )
    .with_code_bundle(),
)

SUMMARY_TEMPLATE = """
{% extends "base" %}
{% block title %}ZAP security findings{% endblock %}
{% block body %}
<div class="scroll"><table>
<tr><th>Risk</th><th class="num">Alert types</th><th class="num">Instances</th>
  <th style="width:50%"></th></tr>
{% for r in risks %}
<tr><td><span class="risk r{{ r.level }}">{{ r.risk }}</span></td>
  <td class="num">{{ r.alerts }}</td><td class="num">{{ r.instances }}</td>
  <td><div class="bar r{{ r.level }}" style="width:{{ (100 * r.instances / peak) | round(1) }}%">
  </div></td></tr>
{% endfor %}
</table></div>
<h3>Findings</h3>
<div class="scroll"><table>
<tr><th>Risk</th><th>Alert</th><th>Confidence</th><th class="num">Instances</th><th>CWE</th>
  <th>Description</th><th>Solution</th></tr>
{% for f in findings %}
<tr><td><span class="risk r{{ f.level }}">{{ f.risk }}</span></td>
  <td>{{ f.name }}<br><code>{{ f.plugin_id }}</code></td>
  <td class="nowrap">{{ f.confidence }}</td><td class="num">{{ f.instances }}</td>
  <td class="nowrap">{% if f.cwe_id > 0 %}<a target="_blank" rel="noopener"
    href="https://cwe.mitre.org/data/definitions/{{ f.cwe_id }}.html">CWE-{{ f.cwe_id }}</a>
    {% endif %}</td>
  <td class="pre">{{ f.description }}</td>
  <td class="pre">{{ f.solution }}{% for ref in f.references %}
    <br><a class="wrap" href="{{ ref }}" target="_blank" rel="noopener">{{ ref }}</a>{% endfor %}</td>
</tr>
{% endfor %}
</table></div>
{% endblock %}
"""


@dataclass
class Finding:
    plugin_id: str
    name: str
    level: int
    risk: str
    confidence: str
    instances: int
    cwe_id: int
    description: str
    solution: str
    references: list[str]


@dataclass
class RiskCount:
    level: int
    risk: str
    alerts: int
    instances: int
