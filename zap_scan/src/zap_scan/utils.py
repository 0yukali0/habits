import asyncio
import html
import re
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from jinja2 import DictLoader, Environment, StrictUndefined

from zap_scan.common import ALERTS_TEMPLATE, BASE_TEMPLATE, Alert, AlertInstance

_templates = Environment(
    loader=DictLoader({"base": BASE_TEMPLATE, "alerts": ALERTS_TEMPLATE}),
    autoescape=True,
    undefined=StrictUndefined,
)


def parse_target(url: str) -> tuple[str, str, int]:
    """Return (origin, host, port) of an http(s) URL."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"Expected an http(s)://<host>[:port]/ URL, got {url!r}")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return f"{parts.scheme}://{parts.netloc}", parts.hostname, port


def parse_address(address: str) -> tuple[str, int]:
    """Return (host, port) of a `host:port` address."""
    match = re.fullmatch(r"([\w.-]+):(\d{1,5})", address.strip())
    if not match or not 0 < int(match[2]) < 65536:
        raise ValueError(f"Expected <host>:<port>, got {address!r}")
    return match[1], int(match[2])


def build_plan(target_url: str, active: bool, minutes: int, report_dir: str) -> dict:
    """ZAP Automation Framework plan: spider, passive scan, optional active scan, reports."""
    origin, _, _ = parse_target(target_url)
    scan = [
        {"type": "spider", "parameters": {"context": "target", "maxDuration": minutes}},
        {"type": "passiveScan-wait", "parameters": {"maxDuration": minutes}},
    ]
    if active:
        scan.append(
            {
                "type": "activeScan",
                "parameters": {"context": "target", "maxScanDurationInMins": minutes},
            }
        )
    reports = [
        {
            "type": "report",
            "parameters": {"template": template, "reportDir": report_dir, "reportFile": name},
        }
        for template, name in (("traditional-json", "zap.json"), ("traditional-html", "zap.html"))
    ]
    return {
        "env": {
            "contexts": [
                {
                    "name": "target",
                    "urls": [target_url],
                    "includePaths": [re.escape(origin) + "(/.*)?"],
                }
            ],
            "parameters": {"failOnError": True, "failOnWarning": False, "progressToStdout": True},
        },
        "jobs": scan + reports,
    }


def plain_text(value: str) -> str:
    """ZAP descriptions are HTML fragments; keep their text, one paragraph per line."""
    text = re.sub(r"</p>\s*<p>", "\n", value or "")
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def parse_alerts(report: dict, target_url: str) -> list[Alert]:
    """Alerts of the target's site in a ZAP traditional-json report, highest risk first."""
    _, host, port = parse_target(target_url)
    alerts: list[Alert] = []
    for site in report.get("site", []):
        if site.get("@host") != host or int(site.get("@port", 0)) != port:
            continue
        for a in site.get("alerts", []):
            alerts.append(
                Alert(
                    plugin_id=str(a["pluginid"]),
                    name=a.get("alert") or a.get("name", ""),
                    risk=int(a["riskcode"]),
                    confidence=int(a["confidence"]),
                    description=plain_text(a.get("desc", "")),
                    solution=plain_text(a.get("solution", "")),
                    references=plain_text(a.get("reference", "")).split(),
                    cwe_id=int(a.get("cweid") or -1),
                    wasc_id=int(a.get("wascid") or -1),
                    instances=[
                        AlertInstance(
                            uri=i.get("uri", ""),
                            method=i.get("method", ""),
                            param=i.get("param", ""),
                            attack=i.get("attack", ""),
                            evidence=i.get("evidence", ""),
                            other_info=plain_text(i.get("otherinfo", "")),
                        )
                        for i in a.get("instances", [])
                    ],
                )
            )
    return sorted(alerts, key=lambda a: (-a.risk, -a.confidence, a.name))


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


@asynccontextmanager
async def tcp_forward(listen_port: int, upstream_host: str, upstream_port: int):
    """Forward 127.0.0.1:listen_port to upstream, like `curl --connect-to`; TLS passes through."""

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            up_reader, up_writer = await asyncio.open_connection(upstream_host, upstream_port)
        except OSError:
            writer.close()
            return
        await asyncio.gather(_pipe(reader, up_writer), _pipe(up_reader, writer))

    server = await asyncio.start_server(handle, "127.0.0.1", listen_port)
    async with server:
        yield


def render_alerts(scan) -> str:
    return _templates.get_template("alerts").render(s=scan)
