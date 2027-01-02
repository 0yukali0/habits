import asyncio
import json
import pathlib
import tempfile

import flyte.report

from zap_scan.common import WebScan, zap_env
from zap_scan.utils import build_plan, parse_alerts, render_web


@zap_env.task(report=True)
async def scan_web(url: str, minutes: int) -> WebScan:
    """Spider the web service at `url` and passively scan its responses with OWASP ZAP."""
    if minutes < 1:
        raise ValueError(f"minutes must be at least 1, got {minutes}")
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        plan = work / "plan.yaml"
        plan.write_text(json.dumps(build_plan(url, minutes, tmp)))
        process = await asyncio.create_subprocess_exec(
            *("/opt/zap/zap.sh", "-cmd", "-silent", "-Xmx2g"),
            *("-dir", str(work / "home"), "-autorun", str(plan)),
        )
        try:
            code = await asyncio.wait_for(process.wait(), 60 * (2 * minutes + 10))
        except TimeoutError:
            process.kill()
            raise
        if code not in (0, 2):
            raise RuntimeError(f"ZAP exited with code {code}, see the task log")
        report = json.loads((work / "zap.json").read_text())
    web = WebScan(url=url, alerts=parse_alerts(report, url))
    await flyte.report.replace.aio(render_web(web))
    return web
