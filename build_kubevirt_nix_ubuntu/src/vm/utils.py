import asyncio
import base64
import json
import re
import shlex

import asyncssh
from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

from vm.common import LABEL, NAMESPACE, NETWORK_DATA, SSH_USER, UBUNTU_ANNOTATION, Vm

ARCHITECTURES = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}


def validate(name: str, ubuntu: str, nixpkgs: str) -> None:
    if not re.fullmatch(r"[a-z]([a-z0-9-]{0,38}[a-z0-9])?", name):
        raise ValueError(f"name must be a lowercase DNS label of at most 40 characters: {name!r}")
    if not re.fullmatch(r"\d{2}\.\d{2}", ubuntu):
        raise ValueError(f"ubuntu must be a release such as 24.04, got {ubuntu!r}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", nixpkgs):
        raise ValueError(f"nixpkgs must be a channel such as nixos-26.11, got {nixpkgs!r}")


def vm_host(name: str) -> str:
    return f"{name}.{NAMESPACE}.svc.cluster.local"


def image_url(ubuntu: str, arch: str) -> str:
    return (
        f"https://cloud-images.ubuntu.com/releases/{ubuntu}/release/"
        f"ubuntu-{ubuntu}-server-cloudimg-{arch}.img"
    )


def vm_manifest(name: str, ubuntu: str, arch: str, cpu: int, memory: str, disk: str) -> dict:
    return {
        "apiVersion": "kubevirt.io/v1",
        "kind": "VirtualMachine",
        "metadata": {
            "name": name,
            "labels": {LABEL: name},
            "annotations": {UBUNTU_ANNOTATION: ubuntu},
        },
        "spec": {
            "runStrategy": "Always",
            "dataVolumeTemplates": [
                {
                    "metadata": {"name": f"{name}-root"},
                    "spec": {
                        "source": {"http": {"url": image_url(ubuntu, arch)}},
                        "storage": {
                            "accessModes": ["ReadWriteOnce"],
                            "volumeMode": "Filesystem",
                            "resources": {"requests": {"storage": disk}},
                        },
                    },
                }
            ],
            "template": {
                "metadata": {"labels": {LABEL: name}},
                "spec": {
                    "architecture": arch,
                    "domain": {
                        "cpu": {"cores": cpu},
                        "memory": {"guest": memory},
                        "devices": {
                            "disks": [
                                {"name": "root", "disk": {"bus": "virtio"}, "bootOrder": 1},
                                {"name": "cloud-init", "disk": {"bus": "virtio"}},
                            ],
                            "interfaces": [{"name": "default", "masquerade": {}}],
                            "rng": {},
                        },
                    },
                    "networks": [{"name": "default", "pod": {}}],
                    "volumes": [
                        {"name": "root", "dataVolume": {"name": f"{name}-root"}},
                        {
                            "name": "cloud-init",
                            "cloudInitNoCloud": {
                                "secretRef": {"name": f"{name}-cloud-init"},
                                "networkData": NETWORK_DATA,
                            },
                        },
                    ],
                },
            },
        },
    }


def service_manifest(name: str) -> dict:
    return {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": name, "labels": {LABEL: name}},
        "spec": {
            "clusterIP": "None",
            "publishNotReadyAddresses": True,
            "selector": {LABEL: name},
            "ports": [{"name": "ssh", "port": 22}],
        },
    }


def secret_manifest(name: str, vm: str, data: dict[str, str]) -> dict:
    return {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": name, "labels": {LABEL: vm}},
        "stringData": data,
    }


def generate_keys() -> dict[str, str]:
    login = asyncssh.generate_private_key("ssh-ed25519")
    host = asyncssh.generate_private_key("ssh-ed25519")
    return {
        "id_ed25519": login.export_private_key().decode(),
        "id_ed25519.pub": login.export_public_key().decode().strip(),
        "host_ed25519": host.export_private_key().decode(),
        "host_ed25519.pub": host.export_public_key().decode().strip(),
    }


def cloud_init(name: str, keys: dict[str, str]) -> str:
    """Cloud-init user data; JSON is valid YAML."""
    return "#cloud-config\n" + json.dumps(
        {
            "hostname": name,
            "ssh_authorized_keys": [keys["id_ed25519.pub"]],
            "ssh_deletekeys": True,
            "ssh_keys": {
                "ed25519_private": keys["host_ed25519"],
                "ed25519_public": keys["host_ed25519.pub"],
            },
        },
        indent=2,
    )


def script(body: str, **env: str) -> str:
    """A bash script failing on the first error, with `env` exported to it."""
    exports = "".join(f"export {key}={shlex.quote(value)}\n" for key, value in env.items())
    return f"set -euo pipefail\n{exports}{body}"


class Cluster:
    """Objects of the VM namespace; `ensure_*` create what is missing and keep what exists."""

    def __init__(self) -> None:
        config.load_incluster_config()
        self.core = client.CoreV1Api()
        self.custom = client.CustomObjectsApi()

    @staticmethod
    def _get_or_none(get, *args):
        try:
            return get(*args)
        except ApiException as e:
            if e.status != 404:
                raise
            return None

    def _kubevirt(self, name: str, plural: str, group: str, version: str) -> dict | None:
        get = self.custom.get_namespaced_custom_object
        return self._get_or_none(get, group, version, NAMESPACE, plural, name)

    def get_vm(self, name: str) -> dict | None:
        return self._kubevirt(name, "virtualmachines", "kubevirt.io", "v1")

    def ensure_vm(self, manifest: dict) -> dict:
        return self.get_vm(
            manifest["metadata"]["name"]
        ) or self.custom.create_namespaced_custom_object(
            "kubevirt.io", "v1", NAMESPACE, "virtualmachines", manifest
        )

    def get_secret(self, name: str) -> dict[str, str] | None:
        secret = self._get_or_none(self.core.read_namespaced_secret, name, NAMESPACE)
        return secret and {k: base64.b64decode(v).decode() for k, v in secret.data.items()}

    def ensure_secret(self, manifest: dict, owner: dict) -> dict[str, str]:
        name = manifest["metadata"]["name"]
        if (data := self.get_secret(name)) is not None:
            return data
        self.core.create_namespaced_secret(NAMESPACE, owned(manifest, owner))
        return manifest["stringData"]

    def patch_secret(self, name: str, data: dict[str, str]) -> None:
        self.core.patch_namespaced_secret(name, NAMESPACE, {"stringData": data})

    def ensure_service(self, manifest: dict, owner: dict) -> None:
        name = manifest["metadata"]["name"]
        if self._get_or_none(self.core.read_namespaced_service, name, NAMESPACE) is None:
            self.core.create_namespaced_service(NAMESPACE, owned(manifest, owner))

    def status(self, name: str) -> str:
        vm = (self.get_vm(name) or {}).get("status", {})
        disk = self._kubevirt(f"{name}-root", "datavolumes", "cdi.kubevirt.io", "v1beta1") or {}
        disk = disk.get("status", {})
        reasons = [
            condition.get("message", "")
            for condition in vm.get("conditions", [])
            if condition["type"] == "PodScheduled" and condition["status"] == "False"
        ]
        status = (
            f"VM {vm.get('printableStatus', 'Pending')}, "
            f"disk {disk.get('phase', 'Pending')} {disk.get('progress', '')}".strip()
        )
        return " - ".join([status, *reasons])


def owned(manifest: dict, owner: dict) -> dict:
    """`manifest` garbage-collected together with the VirtualMachine `owner`."""
    reference = {
        "apiVersion": "kubevirt.io/v1",
        "kind": "VirtualMachine",
        "name": owner["metadata"]["name"],
        "uid": owner["metadata"]["uid"],
    }
    return {**manifest, "metadata": {**manifest["metadata"], "ownerReferences": [reference]}}


async def connect(vm: Vm) -> asyncssh.SSHClientConnection:
    """SSH to the VM with the keys of its access Secret."""
    keys = await asyncio.to_thread(Cluster().get_secret, f"{vm.name}-access")
    if keys is None:
        raise RuntimeError(f"Secret {vm.namespace}/{vm.name}-access does not exist")
    return await asyncssh.connect(
        vm.host,
        username=SSH_USER,
        client_keys=[asyncssh.import_private_key(keys["id_ed25519"])],
        known_hosts=asyncssh.import_known_hosts(f"{vm.host} {keys['host_ed25519.pub']}\n"),
        config=None,
        connect_timeout=15,
        keepalive_interval=30,
    )


async def run(conn: asyncssh.SSHClientConnection, title: str, body: str, timeout: float) -> str:
    """Run a bash script as root on the VM, streaming its output to the task log."""
    print(f"==> {title}", flush=True)
    lines: list[str] = []
    async with asyncio.timeout(timeout):
        async with conn.create_process(
            "sudo bash -s", stderr=asyncssh.STDOUT, errors="replace"
        ) as process:
            process.stdin.write(f"main() {{\n{body}\n}}\nmain </dev/null\n")
            process.stdin.write_eof()
            async for line in process.stdout:
                print(line, end="", flush=True)
                lines.append(line)
            result = await process.wait()
    if result.exit_status != 0:
        tail = "".join(lines[-20:])
        raise RuntimeError(f"{title} exited with code {result.exit_status}:\n{tail}")
    return "".join(lines)


async def write_file(conn: asyncssh.SSHClientConnection, path: str, content: str) -> None:
    """Write a root-owned file readable only by root."""
    target = shlex.quote(path)
    command = f"install -D -m 0600 /dev/stdin {target}"
    await conn.run(f"sudo {command}", input=content, check=True)
