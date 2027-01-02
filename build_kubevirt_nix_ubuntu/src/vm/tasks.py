import asyncio
import platform
import time

import asyncssh

from vm.common import (
    HELM_VERSION,
    INIT_SWARM,
    INSTALL_DOCKER,
    INSTALL_HELM,
    INSTALL_K3S,
    INSTALL_NIX,
    K3S_CLUSTER_CIDR,
    K3S_CLUSTER_DNS,
    K3S_SERVICE_CIDR,
    K3S_VERSION,
    NAMESPACE,
    NIX_VERSION,
    SSH_USER,
    SWARM_ADDR_POOL,
    SYSTEM_NIX,
    UBUNTU_ANNOTATION,
    VERSIONS,
    WAIT_NETWORK,
    Vm,
    vm_env,
)
from vm.utils import (
    ARCHITECTURES,
    Cluster,
    cloud_init,
    connect,
    generate_keys,
    run,
    script,
    secret_manifest,
    service_manifest,
    vm_host,
    vm_manifest,
    write_file,
)

BOOT_TIMEOUT = 45 * 60
INSTALL_TIMEOUT = 60 * 60


@vm_env.task
async def create_vm(name: str, ubuntu: str, cpu: int, memory: str, disk: str) -> Vm:
    """Create the VM, its keys and its Service, then wait until it accepts SSH.

    A VM that already exists is reused as it is.
    """
    arch = ARCHITECTURES[platform.machine()]
    cluster = Cluster()
    owner = cluster.ensure_vm(vm_manifest(name, ubuntu, arch, cpu, memory, disk))
    existing = owner["metadata"].get("annotations", {}).get(UBUNTU_ANNOTATION)
    if existing != ubuntu:
        raise ValueError(f"VM {name} already exists with Ubuntu {existing}, not {ubuntu}")
    keys = cluster.ensure_secret(secret_manifest(f"{name}-access", name, generate_keys()), owner)
    cluster.ensure_secret(
        secret_manifest(f"{name}-cloud-init", name, {"userdata": cloud_init(name, keys)}), owner
    )
    cluster.ensure_service(service_manifest(name), owner)

    vm = Vm(name=name, namespace=NAMESPACE, ubuntu=ubuntu, host=vm_host(name))
    deadline = time.monotonic() + BOOT_TIMEOUT
    seen = ""
    while True:
        status = await asyncio.to_thread(cluster.status, name)
        if status != seen:
            print(status, flush=True)
            seen = status
        try:
            async with await connect(vm) as conn:
                await run(
                    conn, "Wait for cloud-init", "cloud-init status --wait || [ $? = 2 ]", 900
                )
            return vm
        except (OSError, asyncssh.Error, TimeoutError) as e:
            if time.monotonic() > deadline:
                raise TimeoutError(f"No SSH to VM {name} ({status}): {e}") from e
        await asyncio.sleep(10)


@vm_env.task
async def provision_vm(
    vm: Vm, packages_nix: str, nixpkgs: str, k3s: bool, helm: bool, docker: bool, swarm: bool
) -> str:
    """Install the Nix packages and the requested runtimes; return the versions.

    The kubeconfig of k3s is added to the VM's access Secret.
    """
    kubeconfig = ""
    async with await connect(vm) as conn:
        body = script(WAIT_NETWORK, URL=f"https://channels.nixos.org/{nixpkgs}")
        await run(conn, "Wait for the network", body, 600)
        if docker:
            body = script(INSTALL_DOCKER, SSH_USER=SSH_USER)
            await run(conn, "Install Docker", body, INSTALL_TIMEOUT)
        if swarm:
            body = script(INIT_SWARM, SWARM_ADDR_POOL=SWARM_ADDR_POOL)
            await run(conn, "Initialize Swarm", body, INSTALL_TIMEOUT)
        if k3s:
            body = script(
                INSTALL_K3S,
                SSH_USER=SSH_USER,
                VM_HOST=vm.host,
                K3S_VERSION=K3S_VERSION,
                K3S_CLUSTER_CIDR=K3S_CLUSTER_CIDR,
                K3S_SERVICE_CIDR=K3S_SERVICE_CIDR,
                K3S_CLUSTER_DNS=K3S_CLUSTER_DNS,
            )
            await run(conn, "Install k3s", body, INSTALL_TIMEOUT)
            result = await conn.run("sudo cat /etc/rancher/k3s/k3s.yaml", check=True)
            kubeconfig = result.stdout.replace("127.0.0.1", vm.host)
        if helm:
            body = script(INSTALL_HELM, HELM_VERSION=HELM_VERSION)
            await run(conn, "Install Helm", body, INSTALL_TIMEOUT)
        await write_file(conn, "/etc/nix/packages.nix", packages_nix)
        await write_file(conn, "/etc/nix/system.nix", SYSTEM_NIX.replace("@CHANNEL@", nixpkgs))
        body = script(INSTALL_NIX, NIX_VERSION=NIX_VERSION)
        await run(conn, "Install Nix packages", body, INSTALL_TIMEOUT)
        versions = await run(conn, "Versions", script(VERSIONS), 120)
    if kubeconfig:
        await asyncio.to_thread(
            Cluster().patch_secret, f"{vm.name}-access", {"kubeconfig": kubeconfig}
        )
    return versions
