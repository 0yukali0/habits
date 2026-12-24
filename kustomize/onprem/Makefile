SHELL := /bin/bash
CONTEXT ?= colima
KUBECTL := kubectl --context $(CONTEXT)

.PHONY: build
build: traefik/certs/tls.crt auth/secrets/dex.env
	@kustomize build --enable-helm .

.PHONY: apply
apply: traefik/certs/tls.crt auth/secrets/dex.env
	set -o pipefail; kustomize build --enable-helm . | $(KUBECTL) apply --server-side -f -
	$(KUBECTL) -n flyte-operators wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n traefik wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n auth wait --for=condition=Available deployment --all --timeout=600s
	$(KUBECTL) -n flyte wait --for=condition=Available deployment --all --timeout=600s

.PHONY: certs
certs:
	./traefik/gen-certs.sh

traefik/certs/tls.crt:
	./traefik/gen-certs.sh

auth/secrets/dex.env:
	./auth/gen-secrets.sh

.PHONY: password
password: auth/secrets/dex.env
	@echo "admin@flyte.local / $$(cat auth/secrets/admin-password)"
