# habits

## Commands

- `make cluster`: install k3s in a running Colima instance (start it with `colima start`)
- `make deploy`: deploy Flyte and the Ray, Dask and Spark operators to the cluster
- `make lint`: lint `github_repo_activity`

## Directories

- `github_repo_activity/`: Flyte workflow reporting a GitHub repository's commit activity
- `kustomize/onprem/`: manifests for `make deploy`
  - `flyte/`: Flyte and its ingress
  - `operators/`: Ray, Dask and Spark operators
  - `storage/`: PostgreSQL, RustFS (S3) and image registry
  - `traefik/`: HTTPS on localhost with a self-signed certificate
  - `auth/`: Dex login for the console, CLI and SDK
