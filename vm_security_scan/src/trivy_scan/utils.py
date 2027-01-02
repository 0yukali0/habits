import html
import json
from collections import Counter

from report import table
from trivy_scan.common import SEVERITIES, TRIVY_VERSION, CveScan, Vulnerability


def parse_report(text: str) -> CveScan:
    """The first line is the scanned system and every other line a CVE of a package, as JSON.

    A CVE in several packages built from one source, such as the kernel, counts once.
    """
    if not text.strip():
        raise RuntimeError("Trivy did not recognize the VM's operating system")
    os, *lines = map(json.loads, text.splitlines())
    found = {}
    for id, severity, package, installed, fixed, title in lines:
        vulnerability = found.setdefault(
            (id, installed, fixed),
            Vulnerability(
                id=id,
                severity=severity if severity in SEVERITIES else "UNKNOWN",
                packages=[],
                installed=installed,
                fixed=fixed,
                title=title,
            ),
        )
        if package not in vulnerability.packages:
            vulnerability.packages.append(package)
    vulnerabilities = sorted(
        found.values(), key=lambda v: (SEVERITIES.index(v.severity), v.packages, v.id)
    )
    return CveScan(trivy_version=TRIVY_VERSION, os=os, vulnerabilities=vulnerabilities)


def render_cves(scan: CveScan) -> str:
    counts = Counter(v.severity for v in scan.vulnerabilities)
    headers = ["CVE", "Packages", "Installed", "Fixed in", "Title"]
    sections = [
        "<h2>CVEs of the installed Ubuntu packages</h2>",
        f"<p>{html.escape(scan.os)}, Trivy {html.escape(scan.trivy_version)}</p>",
        table(SEVERITIES, [[counts[severity] for severity in SEVERITIES]]),
    ]
    for severity in SEVERITIES:
        rows = [
            [v.id, ", ".join(v.packages), v.installed, v.fixed or "none", v.title]
            for v in scan.vulnerabilities
            if v.severity == severity
        ]
        if rows:
            sections.append(
                f"<details><summary>{severity}: {len(rows)}</summary>{table(headers, rows)}</details>"
            )
    return "".join(sections)
