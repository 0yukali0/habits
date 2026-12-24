SHELL := /bin/bash
CONTEXT ?= colima
KUBECTL := kubectl --context $(CONTEXT)
BRIDGE_HOST ?= host.orb.internal
BRIDGE_PORT ?= 30090
BRIDGE_FLYTE ?= 2.17.2
BRIDGE_SECRET := $(HOME)/.flyte/apple-silicon/secret

.PHONY: build
build:
	@kustomize build --enable-helm .

.PHONY: apply
apply: secrets
	@out=$$(mktemp); trap 'rm -f $$out' EXIT; set -e; \
	kustomize build --enable-helm . > $$out; \
	if ! $(KUBECTL) apply --server-side -f $$out; then \
	  $(KUBECTL) wait --for=condition=Established crd --all --timeout=120s; \
	  $(KUBECTL) apply --server-side -f $$out; \
	fi
	$(KUBECTL) -n flyte-operators wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n traefik wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n auth wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n knative-serving wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n kourier-system wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n flyte wait --for=condition=Available deployment --all --timeout=600s

.PHONY: secrets
secrets: traefik/certs/tls.crt auth/secrets/dex.env $(BRIDGE_SECRET)
	$(KUBECTL) apply --server-side -f namespace.yaml
	set -o pipefail; $(KUBECTL) -n traefik create secret tls traefik-cert --cert=traefik/certs/tls.crt --key=traefik/certs/tls.key --dry-run=client -o yaml | $(KUBECTL) apply -f -
	set -o pipefail; $(KUBECTL) -n auth create secret generic dex-env --from-env-file=auth/secrets/dex.env --dry-run=client -o yaml | $(KUBECTL) apply -f -
	set -o pipefail; $(KUBECTL) -n auth create secret generic oauth2-proxy-env --from-env-file=auth/secrets/oauth2-proxy.env --dry-run=client -o yaml | $(KUBECTL) apply -f -
	@set -o pipefail; printf 'plugins:\n  k8s:\n    apple-silicon-bridge:\n      endpoint: http://%s:%s\n      token-secret: %s\n      host-platform: darwin/arm64\n' $(BRIDGE_HOST) $(BRIDGE_PORT) "$$(cat $(BRIDGE_SECRET))" \
	  | $(KUBECTL) -n flyte create secret generic flyte-apple-silicon --from-file=100-apple-silicon.yaml=/dev/stdin --dry-run=client -o yaml | $(KUBECTL) apply -f -

.PHONY: certs
certs:
	./traefik/gen-certs.sh
	$(MAKE) secrets
	$(KUBECTL) -n traefik rollout restart deployment/traefik

traefik/certs/tls.crt:
	./traefik/gen-certs.sh

auth/secrets/dex.env:
	./auth/gen-secrets.sh

.PHONY: password
password: auth/secrets/dex.env
	@echo "admin@flyte.local / $$(cat auth/secrets/admin-password)"

$(BRIDGE_SECRET):
	@mkdir -p $(dir $@) && umask 077 && openssl rand -hex 32 > $@

.PHONY: bridge
bridge: $(BRIDGE_SECRET)
	uv run --no-project --with 'flyte==$(BRIDGE_FLYTE)' python -c 'from flyte._internal.apple_silicon import _host; \
	print(_host.start_bridge($(BRIDGE_PORT), rewrites={"rustfs-svc.flyte:9000": "localhost:30002", \
	"flyte-binary-http.flyte:8090": "localhost:30089", "flyte-binary-grpc.flyte:8089": "localhost:30089"}))'

.PHONY: bridge-stop
bridge-stop:
	uv run --no-project --with 'flyte==$(BRIDGE_FLYTE)' python -c 'from flyte._internal.apple_silicon import _host; print(_host.stop_bridge())'

WORKLOADS := taskactions.flyte.org services.serving.knative.dev rayjobs.ray.io rayclusters.ray.io \
	daskjobs.kubernetes.dask.org daskclusters.kubernetes.dask.org sparkapplications.sparkoperator.k8s.io

.PHONY: delete
delete:
	for r in $(WORKLOADS); do $(KUBECTL) delete $$r --all -A --ignore-not-found --timeout=120s || true; done
	set -o pipefail; kustomize build --enable-helm . | $(KUBECTL) delete --ignore-not-found --timeout=300s -f -
	$(KUBECTL) delete mutatingwebhookconfiguration flyte-binary-webhook --ignore-not-found
