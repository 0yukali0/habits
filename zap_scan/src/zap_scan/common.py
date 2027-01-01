import pathlib
from dataclasses import dataclass
from datetime import datetime

import flyte

WORKSPACE_ROOT = pathlib.Path(__file__).parent.parent.parent
ZAP_VERSION = "2.17.1"
ZAP_RELEASE = (
    f"https://github.com/zaproxy/zaproxy/releases/download/v{ZAP_VERSION}/"
    f"ZAP_{ZAP_VERSION}_Linux.tar.gz"
)

zap_env = flyte.TaskEnvironment(
    name="zap_scan",
    resources=flyte.Resources(cpu="2", memory="4Gi"),
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_apt_packages("openjdk-21-jre-headless", "curl", "ca-certificates")
    .with_commands(
        [
            f"curl -fsSL {ZAP_RELEASE} | tar -xz -C /opt",
            f"mv /opt/ZAP_{ZAP_VERSION} /opt/zap",
            "rm -f /opt/zap/plugin/webdriverlinux-*.zap",
        ]
    )
    .with_env_vars({"ZAP_HOME": "/opt/zap"})
    .with_uv_project(
        pyproject_file=WORKSPACE_ROOT / "pyproject.toml",
        extra_args="--only-group report",
    )
    .with_code_bundle(),
)

RISKS = ["Informational", "Low", "Medium", "High"]
CONFIDENCES = ["False Positive", "Low", "Medium", "High", "Confirmed"]

BASE_TEMPLATE = """
<style>
  .zap { font: 14px/1.5 system-ui, sans-serif; color: #1f2328; background: #fff; padding: 16px; }
  .zap h2 { margin: 0; font-size: 20px; }
  .zap h3 { margin: 24px 0 4px; font-size: 16px; }
  .zap .sub { color: #59636e; margin: 4px 0 16px; }
  .zap .scroll { overflow-x: auto; }
  .zap table { border-collapse: collapse; width: 100%; }
  .zap th, .zap td { padding: 6px 10px; border-bottom: 1px solid #d1d9e0; text-align: left;
    vertical-align: top; }
  .zap th { background: #f6f8fa; white-space: nowrap; }
  .zap .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .zap .nowrap { white-space: nowrap; }
  .zap .wrap { word-break: break-all; }
  .zap .pre { white-space: pre-wrap; }
  .zap code { font-size: 12px; background: #f6f8fa; padding: 1px 4px; border-radius: 4px; }
  .zap .risk { display: inline-block; padding: 0 8px; border-radius: 10px; color: #fff;
    font-size: 12px; white-space: nowrap; }
  .zap .r3 { background: #cf222e; } .zap .r2 { background: #d4731a; }
  .zap .r1 { background: #bf8700; } .zap .r0 { background: #0969da; }
  .zap .bar { height: 10px; min-width: 2px; border-radius: 2px; }
</style>
<div class="zap">
  <h2>{% block title %}{% endblock %}</h2>
  <p class="sub"><a href="{{ s.target_url }}" target="_blank" rel="noopener">{{ s.target_url }}</a>
    · {{ s.mode }} scan · ZAP {{ s.zap_version }}
    · {{ s.started.strftime("%Y-%m-%d %H:%M:%S") }} to {{ s.finished.strftime("%H:%M:%S") }} UTC
    · {{ s.alerts | length }} alert types</p>
  {% if s.alerts %}{% block body %}{% endblock %}
  {% else %}<p>ZAP raised no alerts.</p>{% endif %}
</div>
"""

ALERTS_TEMPLATE = """
{% extends "base" %}
{% block title %}ZAP alerts{% endblock %}
{% block body %}
{% for a in s.alerts %}
<h3><span class="risk r{{ a.risk }}">{{ a.risk_label }}</span> {{ a.name }}</h3>
<p class="sub">Plugin {{ a.plugin_id }} · confidence {{ a.confidence_label }}
  {% if a.cwe_id > 0 %}· CWE-{{ a.cwe_id }}{% endif %} · {{ a.instances | length }} instances</p>
<div class="scroll"><table>
<tr><th>Method</th><th>URL</th><th>Parameter</th><th>Attack</th><th>Evidence</th></tr>
{% for i in a.instances %}
<tr><td class="nowrap">{{ i.method }}</td><td class="wrap">{{ i.uri }}</td>
  <td class="wrap">{{ i.param }}</td><td class="wrap">{% if i.attack %}<code>{{ i.attack }}</code>
  {% endif %}</td><td class="wrap">{% if i.evidence %}<code>{{ i.evidence }}</code>{% endif %}</td></tr>
{% endfor %}
</table></div>
{% endfor %}
{% endblock %}
"""


@dataclass
class AlertInstance:
    uri: str
    method: str
    param: str
    attack: str
    evidence: str
    other_info: str


@dataclass
class Alert:
    plugin_id: str
    name: str
    risk: int
    confidence: int
    description: str
    solution: str
    references: list[str]
    cwe_id: int
    wasc_id: int
    instances: list[AlertInstance]

    @property
    def risk_label(self) -> str:
        return RISKS[self.risk]

    @property
    def confidence_label(self) -> str:
        return CONFIDENCES[self.confidence]


@dataclass
class ZapScan:
    target_url: str
    mode: str
    zap_version: str
    started: datetime
    finished: datetime
    alerts: list[Alert]
