from dataclasses import dataclass

DIRECTORY = "/opt/services"

FETCH_YAML = """\
mkdir -p "$(dirname "$FILE")"
curl -fsSL --retry 3 "$URL" -o "$FILE"
"""

DEPLOY_COMPOSE = (
    FETCH_YAML
    + """\
docker compose --project-name "$NAME" --file "$FILE" up --detach --remove-orphans --quiet-pull
sleep 10
docker compose --project-name "$NAME" --file "$FILE" ps --all
failed=$(docker ps --all --quiet --filter "label=com.docker.compose.project=$NAME" \\
  | xargs -r docker inspect --format '{{.Name}} {{.State.Status}} {{.State.ExitCode}}' \\
  | awk '$2 == "restarting" || ($2 == "exited" && $3 != 0)')
if [ -n "$failed" ]; then
  echo "Failed containers: $failed"
  exit 1
fi
"""
)

DEPLOY_SWARM = (
    FETCH_YAML
    + """\
docker stack deploy --prune --detach=false --compose-file "$FILE" "$NAME"
docker stack services "$NAME"
"""
)

CHECK_ROLLOUT = """\
rollout() {
  k3s kubectl get --filename "$FILE" --no-headers \\
    --output custom-columns=N:.metadata.namespace,K:.kind,NAME:.metadata.name \\
    | while read -r namespace kind name; do
      case "$kind" in
        Deployment | StatefulSet | DaemonSet)
          k3s kubectl --namespace "$namespace" rollout status "$kind/$name" --timeout="$1" || exit 1 ;;
      esac
    done
}
if ! { rollout 600s && sleep 15 && rollout 30s; }; then
  k3s kubectl get pods --all-namespaces
  exit 1
fi
k3s kubectl get --filename "$FILE"
"""

DEPLOY_HELM = (
    """\
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
if [ -n "$REPO" ]; then
  checkout=$(mktemp -d)
  trap 'rm -rf "$checkout"' EXIT
  git -C "$checkout" init --quiet
  git -C "$checkout" fetch --quiet --depth 1 "$REPO" "$REF"
  git -C "$checkout" checkout --quiet FETCH_HEAD
  CHART="$checkout/$CHART"
fi
helm upgrade --install --dependency-update "$NAME" "$CHART"
mkdir -p "$(dirname "$FILE")"
(umask 077 && helm get manifest "$NAME" > "$FILE")
"""
    + CHECK_ROLLOUT
)

DEPLOY_KUSTOMIZE = (
    """\
mkdir -p "$(dirname "$FILE")"
(umask 077 && k3s kubectl kustomize "$URL" > "$FILE")
applied=
for _ in $(seq 6); do
  if k3s kubectl apply --server-side --filename "$FILE"; then
    applied=1
    break
  fi
  sleep 10
done
[ -n "$applied" ]
"""
    + CHECK_ROLLOUT
)


@dataclass
class Services:
    helm: str = ""
    kustomize: str = ""
    docker_compose: str = ""
    docker_swarm: str = ""
