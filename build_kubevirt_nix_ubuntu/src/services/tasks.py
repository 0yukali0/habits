import flyte.report

from services.common import (
    DEPLOY_COMPOSE,
    DEPLOY_HELM,
    DEPLOY_KUSTOMIZE,
    DEPLOY_SWARM,
    DIRECTORY,
    Services,
)
from services.utils import parse_chart, render
from vm.common import Vm, vm_env
from vm.utils import connect, run, script

DEPLOY_TIMEOUT = 30 * 60


@vm_env.task(report=True)
async def deploy_services(
    vm: Vm,
    versions: str,
    helm_url: str,
    kustomize_url: str,
    docker_compose_yaml_url: str,
    docker_swarm_url: str,
) -> Services:
    """Deploy the service behind each given URL to the VM and report what is running."""
    services = Services()
    async with await connect(vm) as conn:
        if helm_url:
            repo, chart, ref = parse_chart(helm_url)
            body = script(
                DEPLOY_HELM,
                FILE=f"{DIRECTORY}/helm.yaml",
                NAME=vm.name,
                REPO=repo,
                CHART=chart,
                REF=ref,
            )
            services.helm = await run(conn, "Deploy with Helm", body, DEPLOY_TIMEOUT)
        if kustomize_url:
            body = script(DEPLOY_KUSTOMIZE, FILE=f"{DIRECTORY}/kustomize.yaml", URL=kustomize_url)
            services.kustomize = await run(conn, "Deploy with Kustomize", body, DEPLOY_TIMEOUT)
        if docker_compose_yaml_url:
            body = script(
                DEPLOY_COMPOSE,
                FILE=f"{DIRECTORY}/compose.yaml",
                URL=docker_compose_yaml_url,
                NAME=f"{vm.name}-compose",
            )
            services.docker_compose = await run(
                conn, "Deploy with Docker Compose", body, DEPLOY_TIMEOUT
            )
        if docker_swarm_url:
            body = script(
                DEPLOY_SWARM,
                FILE=f"{DIRECTORY}/swarm.yaml",
                URL=docker_swarm_url,
                NAME=f"{vm.name}-swarm",
            )
            services.docker_swarm = await run(conn, "Deploy to Docker Swarm", body, DEPLOY_TIMEOUT)
    await flyte.report.replace.aio(render(vm, versions, services))
    return services
