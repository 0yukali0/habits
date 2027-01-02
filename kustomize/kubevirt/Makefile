SHELL := /bin/bash
CONTEXT ?= colima
UI_PORT ?= 8090
KUBECTL := kubectl --context $(CONTEXT)

.PHONY: build
build:
	@kustomize build .

.PHONY: apply
apply:
	$(KUBECTL) apply --server-side -f ../onprem/namespace.yaml
	@out=$$(mktemp); trap 'rm -f $$out' EXIT; set -e; \
	kustomize build . > $$out; \
	if ! $(KUBECTL) apply --server-side --force-conflicts -f $$out; then \
	  $(KUBECTL) wait --for=condition=Established crd/kubevirts.kubevirt.io crd/cdis.cdi.kubevirt.io --timeout=120s; \
	  $(KUBECTL) apply --server-side --force-conflicts -f $$out; \
	fi
	$(KUBECTL) wait --for=condition=Available cdi/cdi --timeout=600s
	$(KUBECTL) -n kubevirt wait --for=condition=Available kubevirt/kubevirt --timeout=600s
	$(KUBECTL) -n kubevirt-manager wait --for=condition=Available deployment --all --timeout=600s

.PHONY: ui
ui:
	@echo "http://localhost:$(UI_PORT)"
	$(KUBECTL) -n kubevirt-manager port-forward svc/kubevirt-manager $(UI_PORT):8080

.PHONY: delete
delete:
	$(KUBECTL) -n vms delete virtualmachines.kubevirt.io --all --ignore-not-found --timeout=300s || true
	$(KUBECTL) -n kubevirt delete kubevirts.kubevirt.io kubevirt --ignore-not-found --timeout=300s || true
	$(KUBECTL) delete cdis.cdi.kubevirt.io cdi --ignore-not-found --timeout=300s || true
	set -o pipefail; kustomize build . | $(KUBECTL) delete --ignore-not-found --timeout=300s -f -
