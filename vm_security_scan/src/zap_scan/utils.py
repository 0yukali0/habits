import html
import re
from urllib.parse import urlsplit

from report import table
from zap_scan.common import RISKS, Alert, WebScan


def build_plan(url: str, minutes: int, report_dir: str) -> dict:
    """ZAP Automation Framework plan: spider, passive scan and a JSON report."""
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    return {
        "env": {
            "contexts": [
                {"name": "target", "urls": [url], "includePaths": [re.escape(origin) + "(/.*)?"]}
            ],
            "parameters": {"failOnError": True, "failOnWarning": False, "progressToStdout": True},
        },
        "jobs": [
            {"type": "spider", "parameters": {"context": "target", "maxDuration": minutes}},
            {"type": "passiveScan-wait", "parameters": {"maxDuration": minutes}},
            {
                "type": "report",
                "parameters": {
                    "template": "traditional-json",
                    "reportDir": report_dir,
                    "reportFile": "zap.json",
                },
            },
        ],
    }


def plain_text(value: str) -> str:
    """ZAP descriptions are HTML fragments; keep their text, one paragraph per line."""
    text = re.sub(r"</p>\s*<p>", "\n", value or "")
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def parse_alerts(report: dict, url: str) -> list[Alert]:
    """Alerts of the site of `url` in a ZAP traditional-json report, highest risk first."""
    parts = urlsplit(url)
    alerts = [
        Alert(
            name=alert["alert"],
            risk=RISKS[int(alert["riskcode"])],
            description=plain_text(alert.get("desc", "")),
            solution=plain_text(alert.get("solution", "")),
            urls=sorted({instance["uri"] for instance in alert.get("instances", [])}),
        )
        for site in report.get("site", [])
        if site["@host"] == parts.hostname and int(site["@port"]) == parts.port
        for alert in site.get("alerts", [])
    ]
    return sorted(alerts, key=lambda alert: (-RISKS.index(alert.risk), alert.name))


def render_web(web: WebScan) -> str:
    title = f"<h3>{html.escape(web.url)}</h3>"
    if not web.alerts:
        return f"{title}<p>ZAP raised no alerts.</p>"
    rows = [[a.risk, a.name, a.description, a.solution, "\n".join(a.urls)] for a in web.alerts]
    return title + table(["Risk", "Alert", "Description", "Solution", "URLs"], rows)
