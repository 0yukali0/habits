import asyncio
import json
import os
import pathlib
import tempfile
from contextlib import AsyncExitStack
from datetime import UTC, datetime

import flyte.report
from flyte.io import File

from zap_scan.common import ZAP_VERSION, ZapScan, zap_env
from zap_scan.utils import (
    build_plan,
    parse_address,
    parse_alerts,
    parse_target,
    render_alerts,
    tcp_forward,
)


async def run_zap(plan: pathlib.Path, home: pathlib.Path, env: dict, timeout: float) -> None:
    """Run the plan with ZAP's Automation Framework, streaming its output to the task log."""
    zap_sh = pathlib.Path(os.environ.get("ZAP_HOME", "/opt/zap")) / "zap.sh"
    proc = await asyncio.create_subprocess_exec(
        str(zap_sh),
        *("-cmd", "-silent", "-Xmx2g", "-dir", str(home), "-autorun", str(plan)),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
    )

    async def stream() -> None:
        async for line in proc.stdout:
            print(line.decode(errors="replace"), end="", flush=True)
        await proc.wait()

    try:
        await asyncio.wait_for(stream(), timeout)
    except TimeoutError:
        proc.kill()
        raise
    if proc.returncode not in (0, 2):
        raise RuntimeError(f"ZAP exited with code {proc.returncode}, see the task log")


@zap_env.task(report=True)
async def run_zap_scan(
    target_url: str, active: bool, minutes: int, connect_to: str
) -> tuple[ZapScan, File]:
    """Spider and passively scan `target_url` (and actively scan it if `active`) with ZAP.

    `connect_to` (`host:port`) sends the target's connections to another address, keeping its
    host name for TLS and HTTP, e.g. to reach https://<app>.apps.localhost:30081 from a pod.
    """
    if minutes < 1:
        raise ValueError(f"minutes must be at least 1, got {minutes}")
    _, host, port = parse_target(target_url)
    upstream = parse_address(connect_to) if connect_to else None
    started = datetime.now(UTC).replace(microsecond=0)

    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        (work / "home").mkdir()
        (work / "out").mkdir()
        plan = work / "plan.yaml"
        plan.write_text(json.dumps(build_plan(target_url, active, minutes, str(work / "out"))))
        env = dict(os.environ)
        async with AsyncExitStack() as stack:
            if upstream:
                hosts = work / "hosts"
                hosts.write_text(f"127.0.0.1 localhost {host}\n")
                env["JAVA_TOOL_OPTIONS"] = f"-Djdk.net.hosts.file={hosts}"
                await stack.enter_async_context(tcp_forward(port, *upstream))
            await run_zap(plan, work / "home", env, timeout=60 * (3 * minutes + 10))

        report = json.loads((work / "out" / "zap.json").read_text())
        scan = ZapScan(
            target_url=target_url,
            mode="full" if active else "baseline",
            zap_version=report.get("@version", ZAP_VERSION),
            started=started,
            finished=datetime.now(UTC).replace(microsecond=0),
            alerts=parse_alerts(report, target_url),
        )
        html_report = await File.from_local(str(work / "out" / "zap.html"))
    await flyte.report.replace.aio(render_alerts(scan))
    return scan, html_report
