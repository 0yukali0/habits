FLYTE ?= uv run flyte --endpoint dns:///localhost:30089 --insecure
PROJECT ?= flytesnacks
DOMAIN ?= development

.PHONY: lint
lint:
	uv run ruff check .
	uv run ruff format .

.PHONY: deploy
deploy:
	cd ../build_kubevirt_nix_ubuntu && $(FLYTE) deploy --project $(PROJECT) --domain $(DOMAIN) --root-dir src src/main.py env
