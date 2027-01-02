import flyte.report

from trivy_scan.common import SCAN, TEMPLATE, TRIVY_VERSION, CveScan, trivy_env
from trivy_scan.ssh import connect, run_script
from trivy_scan.utils import parse_report, render_cves

REPORT = "/var/tmp/trivy-report"
SCAN_TIMEOUT = 60 * 60


@trivy_env.task(report=True)
async def scan_cves(name: str, host: str) -> CveScan:
    """Find the CVEs of the Ubuntu packages installed on the VM `name` with Trivy.

    Trivy runs in the VM and is removed afterwards.
    """
    async with await connect(name, host) as conn:
        await run_script(
            conn,
            SCAN,
            SCAN_TIMEOUT,
            TRIVY_VERSION=TRIVY_VERSION,
            REPORT=REPORT,
            TEMPLATE=TEMPLATE,
        )
        result = await conn.run(f"sudo cat {REPORT} && sudo rm {REPORT}", check=True)
    scan = parse_report(result.stdout)
    await flyte.report.replace.aio(render_cves(scan))
    return scan
