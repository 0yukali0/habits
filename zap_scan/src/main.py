import flyte
from flyte.io import File

from findings.common import Finding, findings_env
from findings.tasks import summarize_findings
from zap_scan.common import zap_env
from zap_scan.tasks import run_zap_scan

env = flyte.TaskEnvironment(
    name="zap_security_scan",
    resources=flyte.Resources(cpu="1", memory="512Mi"),
    image=findings_env.image,
    depends_on=[zap_env, findings_env],
)


@env.task
async def zap_security_scan(
    target_url: str, active: bool = False, minutes: int = 5, connect_to: str = ""
) -> tuple[list[Finding], File]:
    """Scan a web app with OWASP ZAP; return its findings and ZAP's own HTML report.

    The default baseline scan only spiders and passively inspects responses; `active=True`
    also sends attacks, so use it only against apps you are allowed to test.
    """
    scan, html_report = await run_zap_scan(
        target_url=target_url, active=active, minutes=minutes, connect_to=connect_to
    )
    findings = await summarize_findings(scan=scan)
    return findings, html_report
