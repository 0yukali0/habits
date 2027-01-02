import flyte

from services.common import Services
from services.tasks import deploy_services
from services.utils import check_url, normalize_url, parse_chart
from vm.common import NO_PACKAGES, Vm, vm_env
from vm.tasks import create_vm, provision_vm
from vm.utils import validate

env = flyte.TaskEnvironment(
    name="build_kubevirt_nix_ubuntu",
    resources=flyte.Resources(cpu="500m", memory="512Mi"),
    image=vm_env.image,
    depends_on=[vm_env],
)


@env.task
async def build_kubevirt_nix_ubuntu(
    name: str,
    ubuntu: str = "24.04",
    packages_nix: str = NO_PACKAGES,
    helm_url: str = "",
    kustomize_url: str = "",
    docker_compose_yaml_url: str = "",
    docker_swarm_url: str = "",
    nixpkgs: str = "nixos-26.11",
    cpu: int = 4,
    memory: str = "8Gi",
    disk: str = "40Gi",
) -> tuple[Vm, Services]:
    """Create an Ubuntu VM on KubeVirt with Nix packages and deploy services to it.

    `helm_url` or `kustomize_url` sets up k3s, `docker_compose_yaml_url` sets up Docker and
    `docker_swarm_url` sets up Docker and Swarm; without them only the Nix packages are
    installed. `packages_nix` is a Nix function from `pkgs` to the packages to install, e.g.
    `pkgs: with pkgs; [ ripgrep jq ]`.
    """
    validate(name, ubuntu, nixpkgs)
    helm_url = normalize_url(helm_url)
    kustomize_url = normalize_url(kustomize_url)
    docker_compose_yaml_url = normalize_url(docker_compose_yaml_url)
    docker_swarm_url = normalize_url(docker_swarm_url)
    check_url("helm_url", helm_url, ("http", "https", "oci"))
    check_url("kustomize_url", kustomize_url)
    check_url("docker_compose_yaml_url", docker_compose_yaml_url)
    check_url("docker_swarm_url", docker_swarm_url)
    if helm_url:
        parse_chart(helm_url)

    vm = await create_vm(name=name, ubuntu=ubuntu, cpu=cpu, memory=memory, disk=disk)
    versions = await provision_vm(
        vm=vm,
        packages_nix=packages_nix.strip() or NO_PACKAGES,
        nixpkgs=nixpkgs,
        k3s=bool(helm_url or kustomize_url),
        helm=bool(helm_url),
        docker=bool(docker_compose_yaml_url or docker_swarm_url),
        swarm=bool(docker_swarm_url),
    )
    services = await deploy_services(
        vm=vm,
        versions=versions,
        helm_url=helm_url,
        kustomize_url=kustomize_url,
        docker_compose_yaml_url=docker_compose_yaml_url,
        docker_swarm_url=docker_swarm_url,
    )
    return vm, services
