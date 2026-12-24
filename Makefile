PROFILE ?= default
CONTEXT := $(if $(filter default,$(PROFILE)),colima,colima-$(PROFILE))

.PHONY: lint
lint:
	$(MAKE) -C github_repo_activity lint

.PHONY: cluster
cluster:
	colima kubernetes start --profile $(PROFILE)
	kubectl --context $(CONTEXT) wait --for=condition=Ready node --all --timeout=300s

.PHONY: deploy
deploy:
	$(MAKE) -C kustomize/onprem apply CONTEXT=$(CONTEXT)
