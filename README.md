# habits

## Commands

- `make cluster`: install k3s in a running Colima instance (start it with `colima start`)
- `make deploy`: deploy Flyte and the Ray, Dask and Spark operators to the cluster
- `make argocd`: install Argo CD and let it sync `kustomize/onprem` from GitHub `main`
- `make argocd-ui`: port-forward the Argo CD UI to https://localhost:8080 and print the admin password
- `make bridge` / `make bridge-stop`: start or stop the Apple Silicon bridge on this Mac, for tasks and apps with `gpu="AppleSilicon"`
- `make clean`: stop the bridge and delete everything `make deploy` and `make argocd` applied, including stored data
- `make monitoring`: run smartctl_exporter on this Mac and deploy Prometheus and Grafana to the `orbstack` context (`MONITOR_CONTEXT`); the SMART dashboard is at http://localhost:30300
- `make monitoring-clean`: stop smartctl_exporter and delete everything `make monitoring` applied, including stored metrics
- `make kubevirt`: deploy KubeVirt, CDI and KubeVirt Manager, for `build_kubevirt_nix_ubuntu`
- `make kubevirt-ui`: port-forward KubeVirt Manager to http://localhost:8090; it has no login, so it is not exposed otherwise
- `make kubevirt-clean`: delete KubeVirt, CDI, KubeVirt Manager and every VM in the `vms` namespace, including their disks
- `make lint`: lint `build_kubevirt_nix_ubuntu`, `github_repo_activity`, `vm_security_scan` and `zap_scan`

## Directories

- `build_kubevirt_nix_ubuntu/`: Flyte workflow creating an Ubuntu VM with Nix packages and deploying Helm, Kustomize, Compose and Swarm services to it
- `github_repo_activity/`: Flyte workflow reporting a GitHub repository's commit activity
- `vm_security_scan/`: Flyte workflow building a VM with `build_kubevirt_nix_ubuntu` and scanning it with nmap, ZAP and Trivy
- `zap_scan/`: Flyte workflow scanning a web app, such as a Flyte app, with OWASP ZAP
- `kustomize/argocd/`: Argo CD and the Application for `kustomize/onprem`
- `kustomize/kubevirt/`: KubeVirt, CDI, KubeVirt Manager and the `vms` namespace, for `make kubevirt`
- `kustomize/monitor/`: Prometheus, Grafana and the SMART dashboard for this Mac's SSD, for `make monitoring`
- `kustomize/onprem/`: manifests for `make deploy`
  - `flyte/`: Flyte and its ingress
  - `operators/`: Ray, Dask and Spark operators
  - `storage/`: PostgreSQL, RustFS (S3) and image registry
  - `traefik/`: HTTPS on localhost with a self-signed certificate
  - `auth/`: Dex login for the console, CLI and SDK
  - `knative/`: Knative Serving with Kourier for Flyte apps, served at https://<app>.apps.localhost:30081
