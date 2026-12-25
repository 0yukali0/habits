SHELL := /bin/bash
CONTEXT ?= orbstack
KUBECTL := kubectl --context $(CONTEXT)
EXPORTER_VERSION ?= 0.15.0
EXPORTER_PORT ?= 9633
SMART_DEVICE ?= disk0
SMARTCTL ?= $(shell command -v smartctl)
ARCH := $(subst x86_64,amd64,$(shell uname -m))
EXPORTER_PKG := smartctl_exporter-$(EXPORTER_VERSION).darwin-$(ARCH)
EXPORTER := bin/$(EXPORTER_PKG)/smartctl_exporter
PID := bin/smartctl_exporter.pid

.PHONY: build
build:
	@kustomize build .

.PHONY: apply
apply: exporter
	set -o pipefail; kustomize build . | $(KUBECTL) apply --server-side -f -
	$(KUBECTL) -n monitoring wait --for=condition=Available deployment --all --timeout=300s
	@echo "Grafana:    http://localhost:30300 (SMART dashboard; admin / admin to edit)"
	@echo "Prometheus: http://localhost:30091"

$(EXPORTER):
	@[ -n "$(SMARTCTL)" ] || { echo "smartctl not found: brew install smartmontools" >&2; exit 1; }
	mkdir -p bin
	cd bin && curl -fsSLO https://github.com/prometheus-community/smartctl_exporter/releases/download/v$(EXPORTER_VERSION)/$(EXPORTER_PKG).tar.gz \
	  && curl -fsSL https://github.com/prometheus-community/smartctl_exporter/releases/download/v$(EXPORTER_VERSION)/sha256sums.txt | grep ' $(EXPORTER_PKG).tar.gz$$' | shasum -a 256 -c \
	  && tar xzf $(EXPORTER_PKG).tar.gz && rm $(EXPORTER_PKG).tar.gz

# smartctl_exporter runs on the Mac, listening on 127.0.0.1; pods reach it at host.orb.internal.
.PHONY: exporter
exporter: $(EXPORTER)
	@if [ -f $(PID) ] && kill -0 $$(cat $(PID)) 2>/dev/null; then echo "smartctl_exporter already running (pid $$(cat $(PID)))"; exit 0; fi; \
	SMARTCTL=$(SMARTCTL) nohup $(EXPORTER) --smartctl.path=$(CURDIR)/smart-exporter/smartctl.sh --smartctl.device=$(SMART_DEVICE) \
	  --web.listen-address=127.0.0.1:$(EXPORTER_PORT) > bin/smartctl_exporter.log 2>&1 & echo $$! > $(PID); \
	for i in $$(seq 30); do curl -fs localhost:$(EXPORTER_PORT)/metrics | grep -q '^smartctl_device_smart_status' && { echo "smartctl_exporter running on 127.0.0.1:$(EXPORTER_PORT) (pid $$(cat $(PID)))"; exit 0; }; sleep 1; done; \
	echo "smartctl_exporter has no SMART data, see $(CURDIR)/bin/smartctl_exporter.log" >&2; exit 1

.PHONY: exporter-stop
exporter-stop:
	@if [ -f $(PID) ]; then kill $$(cat $(PID)) 2>/dev/null || true; rm -f $(PID); fi

.PHONY: delete
delete: exporter-stop
	set -o pipefail; kustomize build . | $(KUBECTL) delete --ignore-not-found --timeout=300s -f -
