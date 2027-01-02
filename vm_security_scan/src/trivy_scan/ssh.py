import asyncio
import base64
import shlex

import asyncssh
from kubernetes import client, config

from trivy_scan.common import SSH_USER, VM_NAMESPACE


def read_access(name: str) -> dict[str, str]:
    """The SSH keys `build_kubevirt_nix_ubuntu` made for the VM `name`."""
    config.load_incluster_config()
    secret = client.CoreV1Api().read_namespaced_secret(f"{name}-access", VM_NAMESPACE)
    return {key: base64.b64decode(value).decode() for key, value in secret.data.items()}


async def connect(name: str, host: str) -> asyncssh.SSHClientConnection:
    keys = await asyncio.to_thread(read_access, name)
    return await asyncssh.connect(
        host,
        username=SSH_USER,
        client_keys=[asyncssh.import_private_key(keys["id_ed25519"])],
        known_hosts=asyncssh.import_known_hosts(f"{host} {keys['host_ed25519.pub']}\n"),
        config=None,
        connect_timeout=15,
        keepalive_interval=30,
    )


async def run_script(
    conn: asyncssh.SSHClientConnection, body: str, timeout: float, **env: str
) -> None:
    """Run a bash script as root on the VM, streaming its output to the task log."""
    exports = "".join(f"export {key}={shlex.quote(value)}\n" for key, value in env.items())
    async with asyncio.timeout(timeout):
        async with conn.create_process(
            "sudo bash -s", stderr=asyncssh.STDOUT, errors="replace"
        ) as process:
            process.stdin.write(
                f"main() {{\nset -euo pipefail\n{exports}{body}\n}}\nmain </dev/null\n"
            )
            process.stdin.write_eof()
            async for line in process.stdout:
                print(line, end="", flush=True)
            result = await process.wait()
    if result.exit_status != 0:
        raise RuntimeError(f"Trivy scan exited with code {result.exit_status}, see the task log")
