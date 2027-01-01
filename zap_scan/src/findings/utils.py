from jinja2 import DictLoader, Environment, StrictUndefined

from findings.common import SUMMARY_TEMPLATE, Finding, RiskCount
from zap_scan.common import BASE_TEMPLATE, RISKS, ZapScan

_templates = Environment(
    loader=DictLoader({"base": BASE_TEMPLATE, "summary": SUMMARY_TEMPLATE}),
    autoescape=True,
    undefined=StrictUndefined,
)


def to_findings(scan: ZapScan) -> list[Finding]:
    """One finding per alert type, highest risk first."""
    findings = [
        Finding(
            plugin_id=a.plugin_id,
            name=a.name,
            level=a.risk,
            risk=a.risk_label,
            confidence=a.confidence_label,
            instances=len(a.instances),
            cwe_id=a.cwe_id,
            description=a.description,
            solution=a.solution,
            references=[r for r in a.references if r.startswith(("http://", "https://"))],
        )
        for a in scan.alerts
    ]
    return sorted(findings, key=lambda f: (-f.level, -f.instances, f.name))


def count_by_risk(findings: list[Finding]) -> list[RiskCount]:
    """Alert types and instances per risk level, High to Informational, including zeros."""
    return [
        RiskCount(
            level=level,
            risk=RISKS[level],
            alerts=sum(1 for f in findings if f.level == level),
            instances=sum(f.instances for f in findings if f.level == level),
        )
        for level in reversed(range(len(RISKS)))
    ]


def render_summary(scan: ZapScan, findings: list[Finding]) -> str:
    risks = count_by_risk(findings)
    peak = max((r.instances for r in risks), default=0) or 1
    return _templates.get_template("summary").render(
        s=scan, findings=findings, risks=risks, peak=peak
    )
