from dataclasses import dataclass

from nmap_scan.common import Port
from nmap_scan.utils import render_ports
from trivy_scan.common import CveScan
from trivy_scan.utils import render_cves
from zap_scan.common import WebScan
from zap_scan.utils import render_web


@dataclass
class SecurityScan:
    vm: str
    host: str
    ports: list[Port]
    web: list[WebScan]
    cves: CveScan


def render_scan(scan: SecurityScan) -> str:
    return "".join(
        [
            render_ports(scan.host, scan.ports),
            "<h2>ZAP passive scans</h2>",
            *(render_web(web) for web in scan.web),
            "" if scan.web else "<p>nmap found no web service to scan.</p>",
            render_cves(scan.cves),
        ]
    )
