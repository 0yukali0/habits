import asyncio
from datetime import UTC, datetime

import pytest

from findings.utils import count_by_risk, render_summary, to_findings
from zap_scan.common import ZapScan
from zap_scan.utils import (
    build_plan,
    parse_address,
    parse_alerts,
    parse_target,
    plain_text,
    render_alerts,
    tcp_forward,
)

TARGET = "https://app.apps.localhost:30081/"


def alert(plugin, name, risk, confidence=2, instances=1, cwe="693"):
    return {
        "pluginid": plugin,
        "alert": name,
        "riskcode": str(risk),
        "confidence": str(confidence),
        "desc": "<p>First &amp; one.</p><p>Second.</p>",
        "solution": "<p>Fix it.</p>",
        "reference": "<p>https://a.example/x</p><p>https://b.example/y</p>",
        "cweid": cwe,
        "wascid": "15",
        "instances": [
            {"uri": f"{TARGET}p{i}", "method": "GET", "param": "", "attack": "", "evidence": ""}
            for i in range(instances)
        ],
    }


def report(*alerts, host="app.apps.localhost", port="30081"):
    other = {"@host": "cdn.example", "@port": "443", "alerts": [alert("1", "Other", 3)]}
    return {"site": [other, {"@host": host, "@port": port, "alerts": list(alerts)}]}


def scan(*alerts):
    now = datetime(2026, 12, 25, tzinfo=UTC)
    return ZapScan(TARGET, "baseline", "2.17.1", now, now, parse_alerts(report(*alerts), TARGET))


@pytest.mark.parametrize(
    "url, expected",
    [
        (TARGET, ("https://app.apps.localhost:30081", "app.apps.localhost", 30081)),
        ("https://x.dev/a?b", ("https://x.dev", "x.dev", 443)),
        ("http://x.dev", ("http://x.dev", "x.dev", 80)),
    ],
)
def test_parse_target(url, expected):
    assert parse_target(url) == expected


@pytest.mark.parametrize("url", ["ftp://x.dev/", "x.dev", "https:///a"])
def test_parse_target_rejects(url):
    with pytest.raises(ValueError):
        parse_target(url)


def test_parse_address():
    assert parse_address("traefik.traefik.svc.cluster.local:8444") == (
        "traefik.traefik.svc.cluster.local",
        8444,
    )
    for bad in ("traefik", "a:0", "a:70000", "a:b"):
        with pytest.raises(ValueError):
            parse_address(bad)


def test_build_plan():
    baseline = build_plan(TARGET, active=False, minutes=3, report_dir="/out")
    context = baseline["env"]["contexts"][0]
    assert context["urls"] == [TARGET]
    assert context["includePaths"] == [r"https://app\.apps\.localhost:30081(/.*)?"]
    assert [j["type"] for j in baseline["jobs"]] == [
        "spider",
        "passiveScan-wait",
        "report",
        "report",
    ]
    full = build_plan(TARGET, active=True, minutes=3, report_dir="/out")
    assert full["jobs"][2] == {
        "type": "activeScan",
        "parameters": {"context": "target", "maxScanDurationInMins": 3},
    }


def test_plain_text():
    assert plain_text("<p>a &lt;b&gt;</p>\n<p>c</p>") == "a <b>\nc"


def test_parse_alerts_keeps_target_site_sorted():
    alerts = parse_alerts(
        report(alert("10021", "Low one", 1), alert("10038", "CSP", 2, instances=3)), TARGET
    )
    assert [(a.name, a.risk_label, len(a.instances)) for a in alerts] == [
        ("CSP", "Medium", 3),
        ("Low one", "Low", 1),
    ]
    assert alerts[0].description == "First & one.\nSecond."
    assert alerts[0].references == ["https://a.example/x", "https://b.example/y"]
    assert parse_alerts(report(alert("1", "x", 1), port="443"), TARGET) == []


def test_findings_and_risk_counts():
    s = scan(alert("2", "B", 1, instances=2), alert("1", "A", 3, cwe="-1"), alert("3", "C", 1))
    findings = to_findings(s)
    assert [(f.name, f.risk, f.instances) for f in findings] == [
        ("A", "High", 1),
        ("B", "Low", 2),
        ("C", "Low", 1),
    ]
    assert [(r.risk, r.alerts, r.instances) for r in count_by_risk(findings)] == [
        ("High", 1, 1),
        ("Medium", 0, 0),
        ("Low", 2, 3),
        ("Informational", 0, 0),
    ]


def test_reports_escape_and_handle_empty():
    a = alert("1", "<script>x</script>", 2)
    a["instances"][0]["evidence"] = "<img src=x onerror=alert(1)>"
    s = scan(a)
    for html in (render_alerts(s), render_summary(s, to_findings(s))):
        assert "<script>" not in html and "&lt;script&gt;" in html
        assert "<img" not in html
    empty = scan()
    assert "no alerts" in render_alerts(empty)
    assert "no alerts" in render_summary(empty, [])


def test_tcp_forward():
    async def go():
        async def echo(reader, writer):
            writer.write(b"echo:" + await reader.read(100))
            await writer.drain()
            writer.close()

        upstream = await asyncio.start_server(echo, "127.0.0.1", 0)
        up_port = upstream.sockets[0].getsockname()[1]
        probe = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
        listen_port = probe.sockets[0].getsockname()[1]
        probe.close()
        await probe.wait_closed()
        async with upstream, tcp_forward(listen_port, "127.0.0.1", up_port):
            reader, writer = await asyncio.open_connection("127.0.0.1", listen_port)
            writer.write(b"hi")
            await writer.drain()
            data = await reader.read()
            writer.close()
            return data

    assert asyncio.run(go()) == b"echo:hi"
