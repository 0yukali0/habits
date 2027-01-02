import json
import subprocess

import pytest

from nmap_scan.common import Port
from nmap_scan.utils import nmap_command, parse_nmap, web_urls
from summary import SecurityScan, render_scan
from trivy_scan.common import SCAN
from trivy_scan.utils import parse_report, render_cves
from zap_scan.common import Alert, WebScan
from zap_scan.utils import build_plan, parse_alerts

XML = """<nmaprun><host><ports>
<port protocol="tcp" portid="8443"><state state="open"/>
  <service name="http" product="nginx" version="1.29" tunnel="ssl"/></port>
<port protocol="tcp" portid="22"><state state="open"/><service name="ssh"/>
  <script id="ssh-hostkey" output=" key &lt;b&gt; "/></port>
<port protocol="tcp" portid="9999"><state state="open"/></port>
<port protocol="tcp" portid="25"><state state="filtered"/></port>
</ports></host></nmaprun>"""


def port(number, service="http", tls=False):
    return Port(number=number, service=service, product="", tls=tls)


def test_nmap_command_rejects_options():
    assert nmap_command("vm.vms.svc.cluster.local", "/o.xml")[-1] == "vm.vms.svc.cluster.local"
    for bad in ("-iL", "a b", "", "a;b", "10.0.0.0/8"):
        with pytest.raises(ValueError):
            nmap_command(bad, "/o.xml")


def test_parse_nmap():
    ports = parse_nmap(XML)
    assert [(p.number, p.service, p.product, p.tls) for p in ports] == [
        (22, "ssh", "", False),
        (8443, "http", "nginx 1.29", True),
        (9999, "unknown", "", False),
    ]
    assert ports[0].scripts[0].output == "key <b>"


@pytest.mark.parametrize("xml", ["<nmaprun/>", '<nmaprun><host timedout="true"/></nmaprun>'])
def test_parse_nmap_incomplete(xml):
    with pytest.raises(RuntimeError):
        parse_nmap(xml)


def test_web_urls_skip_infrastructure():
    ports = [
        port(22, "ssh"),
        port(6443, tls=True),
        port(8081),
        port(8443, tls=True),
        port(5432, "postgresql"),
        port(31076),
    ]
    assert web_urls("vm", ports) == ["http://vm:8081/", "https://vm:8443/"]


def test_zap_alerts():
    url = "http://vm:8081/"
    alert = {"alert": "a", "riskcode": "1", "desc": "<p>x &amp; y</p>", "instances": [{"uri": url}]}
    sites = [
        {"@host": "vm", "@port": "8081", "alerts": [alert, {"alert": "b", "riskcode": "3"}]},
        {"@host": "other", "@port": "80", "alerts": [alert]},
    ]
    alerts = parse_alerts({"site": sites}, url)
    assert [(a.name, a.risk, a.description, a.urls) for a in alerts] == [
        ("b", "High", "", []),
        ("a", "Low", "x & y", [url]),
    ]
    assert build_plan(url, 2, "/out")["env"]["contexts"][0]["urls"] == [url]


def test_trivy_script_parses():
    subprocess.run(["bash", "-n"], input=SCAN, text=True, check=True)


def test_render_scan_escapes():
    alert = Alert(name="<script>", risk="Low", description="", solution="", urls=[])
    cves = parse_report(trivy_report(cve("CVE-1", "HIGH", title="<i>"), cve("CVE-2", "LOW")))
    web = [WebScan("http://vm/", [alert])]
    page = render_scan(SecurityScan("vm", "vm.host", parse_nmap(XML), web, cves))
    assert "&lt;script&gt;" in page and "CVE-1" in page and "CVE-2" in page
    assert not any(tag in page for tag in ("<script>", "<b>", "<i>"))
    assert "no web service" in render_scan(SecurityScan("vm", "h", [], [], cves))


def trivy_report(*cves):
    return "".join(json.dumps(line) + "\n" for line in ("vm (ubuntu 24.04)", *cves))


def cve(id, severity, fixed="", title="", package="p"):
    return [id, severity, package, "1", fixed, title]


def test_parse_report():
    low, critical = cve("CVE-1", "LOW"), cve("CVE-2", "CRITICAL", fixed="2")
    scan = parse_report(trivy_report(low, critical, low, cve("CVE-1", "LOW", package="q")))
    assert scan.os == "vm (ubuntu 24.04)"
    assert [(v.id, v.packages, v.fixed) for v in scan.vulnerabilities] == [
        ("CVE-2", ["p"], "2"),
        ("CVE-1", ["p", "q"], ""),
    ]
    assert parse_report(trivy_report()).vulnerabilities == []
    with pytest.raises(RuntimeError):
        parse_report("")


def test_render_cves():
    page = render_cves(parse_report(trivy_report(cve("CVE-1", "HIGH", title="<script>"))))
    assert "HIGH: 1" in page and "LOW: " not in page
    assert "&lt;script&gt;" in page and "<script>" not in page
