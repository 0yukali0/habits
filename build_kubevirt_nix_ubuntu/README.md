# build_kubevirt_nix_ubuntu

Creates an Ubuntu VM on [KubeVirt](https://kubevirt.io/), installs the packages you declare in
Nix, and deploys services to it from URLs. Only the runtimes those services need are set up:

| Input | Service | Sets up |
| --- | --- | --- |
| `helm_url` | Helm chart | k3s, Helm |
| `kustomize_url` | Kustomize directory | k3s |
| `docker_compose_yaml_url` | Compose file | Docker with Compose |
| `docker_swarm_url` | Swarm stack file | Docker with Compose, single-node Swarm |

The tasks are:

- `create_vm`: imports the Ubuntu cloud image into a disk, boots the VM and waits for SSH.
- `provision_vm`: installs the Nix packages and the runtimes above.
- `deploy_services`: deploys each service and fails if it does not stay up. Its report lists the
  installed versions and what is running.

## Install

Deploy Flyte and KubeVirt from the repository root, then install the project:

```bash
make deploy
make kubevirt
uv sync
```

VMs need `/dev/kvm` on the node. On an M3 or later Mac, create the Colima cluster with nested
virtualization, then run `make cluster` and the commands above:

```bash
colima start --vm-type vz --nested-virtualization --cpus 4 --memory 10 --disk 80
```

Nested VMs are very slow unless huge pages back their memory, slow enough that k3s times out
and never starts in the VM. Turn them on before creating a VM, and again after each
`colima start`:

```bash
colima ssh -- sudo sh -c '
  cd /sys/kernel/mm/transparent_hugepage
  echo always > enabled
  echo always > defrag
  echo 1000 > khugepaged/scan_sleep_millisecs
  echo 16384 > khugepaged/pages_to_scan
  sysctl -w vm.compaction_proactiveness=80 vm.min_free_kbytes=262144
  echo 3 > /proc/sys/vm/drop_caches
  echo 1 > /proc/sys/vm/compact_memory'
```

With 10 GB for Colima, pass `--cpu 2 --memory 4Gi` to the workflow and run one VM at a time.

OrbStack has no `/dev/kvm`, so VMs do not start there.

## Run

`examples/` has nginx for each kind of service. With Helm and Kustomize on k3s:

```bash
EXAMPLES=build_kubevirt_nix_ubuntu/examples

uv run flyte --endpoint dns:///localhost:30089 --insecure \
    run --project flytesnacks --domain development --follow --root-dir src \
    src/main.py build_kubevirt_nix_ubuntu \
    --name k8s-nginx \
    --helm_url "https://github.com/0yukali0/habits//$EXAMPLES/helm?ref=main" \
    --kustomize_url "https://github.com/0yukali0/habits//$EXAMPLES/kustomize?ref=main"
```

With Docker Compose and Docker Swarm:

```bash
RAW=https://raw.githubusercontent.com/0yukali0/habits/main/build_kubevirt_nix_ubuntu/examples

uv run flyte --endpoint dns:///localhost:30089 --insecure \
    run --project flytesnacks --domain development --follow --root-dir src \
    src/main.py build_kubevirt_nix_ubuntu \
    --name docker-nginx \
    --docker_compose_yaml_url "$RAW/docker-compose/compose.yaml" \
    --docker_swarm_url "$RAW/docker-swarm/stack.yaml"
```

All four can also go to one VM. In the VM, nginx answers on port 8081 for Compose, 8082 for
Swarm, 8083 for Helm and 8084 for Kustomize.

URLs must be reachable from the VM without a login:

- `helm_url`: a chart directory in git, `https://<repository>//<directory>?ref=<branch>`, a
  `.tgz` package or `oci://<registry>/<chart>`
- `kustomize_url`: any remote target `kubectl apply -k` accepts
- `docker_compose_yaml_url`, `docker_swarm_url`: the YAML file itself. Only that file is
  downloaded, so it cannot refer to files next to it.

GitHub pages of a directory (`/tree/`) or file (`/blob/`) work too, unless the branch name
contains a slash.

| Other input | Meaning |
| --- | --- |
| `name` | VM name |
| `ubuntu` | Ubuntu release, `24.04` by default |
| `packages_nix` | Nix function from `pkgs` to a list of packages, `pkgs: with pkgs; [ ripgrep jq ]` |
| `nixpkgs` | nixpkgs channel the packages come from, `nixos-26.11` by default |
| `cpu`, `memory`, `disk` | VM size, 4 cores, `8Gi` and `40Gi` by default |

Running it again with the same `name` keeps the VM and its size, makes the Nix packages match
`packages_nix` and redeploys the given services. Services left out are not removed.

Images must support the VM's architecture, which is the node's: arm64 on Apple silicon.

Swarm and k3s services come back when the VM restarts; Compose services only do with
`restart: unless-stopped` in the Compose file.

k3s runs without Traefik, so ports 80 and 443 stay free for Compose and Swarm.

## Use the VM

Its keys and kubeconfig are in the Secret `<name>-access`. Pods reach every port of the VM at
`<name>.vms.svc.cluster.local`. From your computer:

```bash
kubectl -n vms get secret k8s-nginx-access -o jsonpath='{.data.id_ed25519}' | base64 -d > k8s-nginx.key
chmod 600 k8s-nginx.key
kubectl -n vms port-forward "$(kubectl -n vms get pod -l habits.dev/vm=k8s-nginx -o name)" 2222:22 8083:8083
ssh -i k8s-nginx.key -p 2222 ubuntu@localhost
```

Shut the VM down and keep its disk; `Always` starts it again:

```bash
kubectl -n vms patch virtualmachine k8s-nginx --type merge -p '{"spec":{"runStrategy":"Halted"}}'
```

Delete the VM with its disk, Secrets and Service:

```bash
kubectl -n vms delete virtualmachine k8s-nginx
```

## Test

```bash
uv run pytest
```
