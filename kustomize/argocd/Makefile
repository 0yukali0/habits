SHELL := /bin/bash
CONTEXT ?= colima
KUBECTL := kubectl --context $(CONTEXT)

.PHONY: build
build:
	@kustomize build .

.PHONY: apply
apply:
	set -o pipefail; kustomize build . | $(KUBECTL) apply --server-side --force-conflicts -f -
	$(KUBECTL) wait --for=condition=Established crd/applications.argoproj.io --timeout=120s
	$(KUBECTL) -n argocd wait --for=condition=Available deployment --all --timeout=600s
	$(MAKE) -C ../onprem secrets CONTEXT=$(CONTEXT)
	$(KUBECTL) apply --server-side -f application.yaml

.PHONY: ui
ui:
	@echo "https://localhost:8080 admin / $$($(KUBECTL) -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d)"
	$(KUBECTL) -n argocd port-forward svc/argocd-server 8080:443

.PHONY: delete-app
delete-app:
	$(KUBECTL) -n argocd delete application onprem --ignore-not-found || true

.PHONY: delete
delete: delete-app
	set -o pipefail; kustomize build . | $(KUBECTL) delete --ignore-not-found --timeout=300s -f -
