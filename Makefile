PROFILE ?= default
CONTEXT := $(if $(filter default,$(PROFILE)),colima,colima-$(PROFILE))
MONITOR_CONTEXT ?= orbstack

.PHONY: lint
lint:
	$(MAKE) -C build_kubevirt_nix_ubuntu lint
	$(MAKE) -C github_repo_activity lint
	$(MAKE) -C vm_security_scan lint
	$(MAKE) -C zap_scan lint

.PHONY: cluster
cluster:
	colima kubernetes start --profile $(PROFILE)
	kubectl --context $(CONTEXT) wait --for=condition=Ready node --all --timeout=300s

.PHONY: deploy
deploy:
	$(MAKE) -C kustomize/onprem apply CONTEXT=$(CONTEXT)

.PHONY: argocd
argocd:
	$(MAKE) -C kustomize/argocd apply CONTEXT=$(CONTEXT)

.PHONY: argocd-ui
argocd-ui:
	$(MAKE) -C kustomize/argocd ui CONTEXT=$(CONTEXT)

.PHONY: bridge
bridge:
	$(MAKE) -C kustomize/onprem bridge

.PHONY: bridge-stop
bridge-stop:
	$(MAKE) -C kustomize/onprem bridge-stop

.PHONY: clean
clean: bridge-stop
	$(MAKE) -C kustomize/argocd delete-app CONTEXT=$(CONTEXT)
	$(MAKE) -C kustomize/onprem delete CONTEXT=$(CONTEXT)
	$(MAKE) -C kustomize/argocd delete CONTEXT=$(CONTEXT)

.PHONY: monitoring
monitoring:
	$(MAKE) -C kustomize/monitor apply CONTEXT=$(MONITOR_CONTEXT)

.PHONY: monitoring-clean
monitoring-clean:
	$(MAKE) -C kustomize/monitor delete CONTEXT=$(MONITOR_CONTEXT)

.PHONY: kubevirt
kubevirt:
	$(MAKE) -C kustomize/kubevirt apply CONTEXT=$(CONTEXT)

.PHONY: kubevirt-ui
kubevirt-ui:
	$(MAKE) -C kustomize/kubevirt ui CONTEXT=$(CONTEXT)

.PHONY: kubevirt-clean
kubevirt-clean:
	$(MAKE) -C kustomize/kubevirt delete CONTEXT=$(CONTEXT)
