# zap_scan

Scans a web app with [OWASP ZAP](https://www.zaproxy.org/) 2.17.1 through its Automation
Framework and reports the findings in the Flyte UI:

- `run_zap_scan`: spiders the app and passively scans every response; with `--active true`
  it also runs an active scan. Its report lists every alert with the affected URLs and
  evidence, and it returns ZAP's own HTML report as a file.
- `summarize_findings`: its report counts alerts per risk level and shows each alert type
  with its description, solution and references.

The active scan sends attacks such as SQL injection and XSS payloads. Run it only against
apps you are allowed to test.

## Install

```bash
uv sync
```

## Scan a Flyte app on this cluster

Flyte apps are served at `https://<app>.apps.localhost:30081`, a name that only resolves to
your Mac. Pass `--connect_to traefik.traefik.svc.cluster.local:8444` so the scan pod connects
to Traefik's `apps` entrypoint instead, while keeping the app's host name for TLS and routing:

```bash
uv run flyte run --project flytesnacks --domain development --follow --root-dir src \
    src/main.py zap_security_scan \
    --target_url "https://<app>.apps.localhost:30081/" \
    --connect_to traefik.traefik.svc.cluster.local:8444 \
    --minutes 5
```

Add `--active true` for a full scan. `--minutes` caps the spider, the passive scan and the
active scan each.

## Scan any other URL

```bash
uv run flyte run --project flytesnacks --domain development --follow --root-dir src \
    src/main.py zap_security_scan --target_url "https://example.com/"
```

## Run locally

Requires Java 17 or later.

```bash
curl -fsSL https://github.com/zaproxy/zaproxy/releases/download/v2.17.1/ZAP_2.17.1_Linux.tar.gz \
    | tar -xz -C /tmp
export ZAP_HOME=/tmp/ZAP_2.17.1

uv run flyte run --local --root-dir src \
    src/main.py zap_security_scan --target_url "https://<app>.apps.localhost:30081/"
```

## Test

```bash
uv run pytest
```
