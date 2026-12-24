SHELL := /bin/bash
CONTEXT ?= colima
KUBECTL := kubectl --context $(CONTEXT)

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
secrets: traefik/certs/tls.crt auth/secrets/dex.env
	$(KUBECTL) apply --server-side -f namespace.yaml
	set -o pipefail; $(KUBECTL) -n traefik create secret tls traefik-cert --cert=traefik/certs/tls.crt --key=traefik/certs/tls.key --dry-run=client -o yaml | $(KUBECTL) apply -f -
	set -o pipefail; $(KUBECTL) -n auth create secret generic dex-env --from-env-file=auth/secrets/dex.env --dry-run=client -o yaml | $(KUBECTL) apply -f -
	set -o pipefail; $(KUBECTL) -n auth create secret generic oauth2-proxy-env --from-env-file=auth/secrets/oauth2-proxy.env --dry-run=client -o yaml | $(KUBECTL) apply -f -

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
