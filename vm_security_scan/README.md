# vm_security_scan

Builds a VM with its services through `build_kubevirt_nix_ubuntu`, then scans it:

1. `build_kubevirt_nix_ubuntu` creates the VM, or reuses it, and deploys the services.
2. `scan_ports`: nmap scans every TCP port of the VM, detects the services behind them and runs
   its `default and safe` scripts.
3. `scan_web`: [OWASP ZAP](https://www.zaproxy.org/) passively scans each web service nmap found, one at a time. It sends no
   attacks.
4. `scan_cves`: [Trivy](https://trivy.dev/) finds the CVEs of the installed Ubuntu packages. It is
   downloaded into the VM and removed after the scan.

The report of `vm_security_scan` lists the open ports, the ZAP alerts of each web service and the
CVEs of the installed Ubuntu packages by severity, with the version fixing them. A CVE in several
packages built from one source, such as the kernel, counts once. Trivy does not scan what came from
Nix, container images, k3s or Helm.

ZAP skips the ports of SSH, k3s and Swarm themselves and the k3s NodePorts (30000-32767), which
nmap still reports.

The scanners are in `src/nmap_scan`, `src/zap_scan` and `src/trivy_scan`.

## Install

Set up Flyte and KubeVirt as described in `../build_kubevirt_nix_ubuntu/README.md`, then deploy
`build_kubevirt_nix_ubuntu`, which this workflow calls. Deploy again after changing it:

```bash
uv sync
make deploy
```

## Run

```bash
RAW=https://raw.githubusercontent.com/0yukali0/habits/main/build_kubevirt_nix_ubuntu/examples

uv run flyte --endpoint dns:///localhost:30089 --insecure \
    run --project flytesnacks --domain development --follow --root-dir src \
    src/main.py vm_security_scan \
    --name docker-nginx \
    --docker_compose_yaml_url "$RAW/docker-compose/compose.yaml" \
    --docker_swarm_url "$RAW/docker-swarm/stack.yaml"
```

The inputs are those of `build_kubevirt_nix_ubuntu`, plus `zap_minutes`, which caps ZAP's spider
and its passive scan each, 5 by default.

ZAP requests 2 CPUs and 4 GiB of memory while the VM is running, and its pod stays `Pending`
until the node has them free. With 4 CPUs and 10 GB for Colima, that leaves room for a VM of
`--memory 2Gi` and nothing else.

## Test

```bash
uv run pytest
```
