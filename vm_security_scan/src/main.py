import flyte
import flyte.remote
import flyte.report

from nmap_scan.common import nmap_env
from nmap_scan.tasks import scan_ports
from nmap_scan.utils import web_urls
from summary import SecurityScan, render_scan
from trivy_scan.common import trivy_env
from trivy_scan.tasks import scan_cves
from zap_scan.common import zap_env
from zap_scan.tasks import scan_web

env = flyte.TaskEnvironment(
    name="vm_security_scan",
    resources=flyte.Resources(cpu="100m", memory="300Mi"),
    image=trivy_env.image,
    depends_on=[nmap_env, zap_env, trivy_env],
)

build_vm = flyte.remote.Task.get(
    "build_kubevirt_nix_ubuntu.build_kubevirt_nix_ubuntu", auto_version="latest"
)


@env.task(report=True)
async def vm_security_scan(
    name: str,
    helm_url: str = "",
    kustomize_url: str = "",
    docker_compose_yaml_url: str = "",
    docker_swarm_url: str = "",
    ubuntu: str = "24.04",
    packages_nix: str = "pkgs: with pkgs; [ ]",
    nixpkgs: str = "nixos-26.11",
    cpu: int = 4,
    memory: str = "8Gi",
    disk: str = "40Gi",
    zap_minutes: int = 5,
) -> SecurityScan:
    """Build a VM with its services, then scan them with nmap, OWASP ZAP and Trivy.

    The VM inputs are those of `build_kubevirt_nix_ubuntu`. nmap scans every TCP port of the VM
    and ZAP passively each web service nmap finds, one at a time. Trivy then lists the
    CVEs of the installed Ubuntu packages.
    """
    vm, _ = await build_vm(
        name=name,
        ubuntu=ubuntu,
        packages_nix=packages_nix,
        helm_url=helm_url,
        kustomize_url=kustomize_url,
        docker_compose_yaml_url=docker_compose_yaml_url,
        docker_swarm_url=docker_swarm_url,
        nixpkgs=nixpkgs,
        cpu=cpu,
        memory=memory,
        disk=disk,
    )
    ports = await scan_ports(host=vm.host)
    web = [await scan_web(url=url, minutes=zap_minutes) for url in web_urls(vm.host, ports)]
    cves = await scan_cves(name=vm.name, host=vm.host)
    scan = SecurityScan(vm=vm.name, host=vm.host, ports=ports, web=web, cves=cves)
    await flyte.report.replace.aio(render_scan(scan))
    return scan
