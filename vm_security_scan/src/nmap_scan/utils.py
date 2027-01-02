import html
import re
from xml.etree import ElementTree

from nmap_scan.common import (
    INFRASTRUCTURE_PORTS,
    NODE_PORTS,
    Port,
    Script,
)
from report import table


def nmap_command(host: str, output: str) -> list[str]:
    """Scan every TCP port of `host`, detect services and run nmap's safe default scripts."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host):
        raise ValueError(f"Expected a host name or IPv4 address, got {host!r}")
    return [
        *("nmap", "-sT", "-sV", "-Pn", "-n", "-T4", "-p-"),
        *("--script", "default and safe", "--host-timeout", "20m"),
        *("--stats-every", "30s", "-oX", output, host),
    ]


def parse_nmap(xml: str) -> list[Port]:
    """Open ports of an nmap XML report."""
    host = ElementTree.fromstring(xml).find("host")
    if host is None or host.get("timedout") == "true":
        raise RuntimeError("nmap did not finish scanning the host, see the task log")
    ports = []
    for element in host.iterfind("ports/port"):
        if element.find("state").get("state") != "open":
            continue
        service = element.find("service")
        attributes = service.attrib if service is not None else {}
        ports.append(
            Port(
                number=int(element.get("portid")),
                service=attributes.get("name", "unknown"),
                product=" ".join(
                    attributes[key] for key in ("product", "version") if attributes.get(key)
                ),
                tls=attributes.get("tunnel") == "ssl",
                scripts=[
                    Script(id=s.get("id"), output=s.get("output", "").strip())
                    for s in element.iterfind("script")
                ],
            )
        )
    return sorted(ports, key=lambda port: port.number)


def web_urls(host: str, ports: list[Port]) -> list[str]:
    """URLs of the web services on `ports`, without those of SSH, k3s and Swarm themselves."""
    return [
        f"{'https' if port.tls or port.service.startswith('https') else 'http'}://{host}:{port.number}/"
        for port in ports
        if "http" in port.service
        and port.number not in INFRASTRUCTURE_PORTS
        and port.number not in NODE_PORTS
    ]


def render_ports(host: str, ports: list[Port]) -> str:
    rows = [
        [
            port.number,
            port.service + (" (TLS)" if port.tls else ""),
            port.product,
            "\n".join(f"{script.id}: {script.output}" for script in port.scripts),
        ]
        for port in ports
    ]
    return (
        f"<h2>Open ports of {html.escape(host)}</h2>"
        f"{table(['Port', 'Service', 'Product', 'Scripts'], rows)}"
    )
