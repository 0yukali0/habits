import flyte.report

from findings.common import Finding, findings_env
from findings.utils import render_summary, to_findings
from zap_scan.common import ZapScan


@findings_env.task(report=True)
async def summarize_findings(scan: ZapScan) -> list[Finding]:
    """Summarize the scan by risk level and report each alert type with its solution."""
    findings = to_findings(scan)
    await flyte.report.replace.aio(render_summary(scan, findings))
    return findings
