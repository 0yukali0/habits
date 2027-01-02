import asyncio
import pathlib
import tempfile

import flyte.report

from nmap_scan.common import Port, nmap_env
from nmap_scan.utils import nmap_command, parse_nmap, render_ports


@nmap_env.task(report=True)
async def scan_ports(host: str) -> list[Port]:
    """Find the open TCP ports of `host` and the services behind them with nmap."""
    with tempfile.TemporaryDirectory() as tmp:
        output = pathlib.Path(tmp) / "nmap.xml"
        process = await asyncio.create_subprocess_exec(*nmap_command(host, str(output)))
        if await process.wait() != 0:
            raise RuntimeError(f"nmap exited with code {process.returncode}, see the task log")
        ports = parse_nmap(output.read_text())
    await flyte.report.replace.aio(render_ports(host, ports))
    return ports
