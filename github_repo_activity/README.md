# github_repo_activity

## Install

```bash
uv sync
```

## Run locally

```bash
export GITHUB_TOKEN=$(gh auth token)

uv run flyte run --local --root-dir src \
    src/main.py github_repo_activity \
    --repo_url "<github repo url>" --branch main --days 30
```

## Create a GitHub token

```bash
# 1. Open the fine-grained token page (macOS; otherwise paste the URL in a browser)
open https://github.com/settings/personal-access-tokens/new
# 2. Token name: flyte-github-repo-activity
# 3. Expiration: pick a date
# 4. Repository access: Public repositories
# 5. Permissions: add none
# 6. Generate token, then copy it (github_pat_...); it is shown only once
```

## Create the Flyte secret

```bash
# Option A: dedicated token. Paste it at the "Enter secret value:" prompt
uv run flyte create secret GITHUB_TOKEN --project flytesnacks --domain development

# Option B: reuse the token of your gh login (broader permissions)
uv run flyte create secret GITHUB_TOKEN --project flytesnacks --domain development \
    --value "$(gh auth token)"
```

## Submit with flyte run

```bash
uv run flyte run --project flytesnacks --domain development --follow --root-dir src \
    src/main.py github_repo_activity \
    --repo_url "<github repo url>" --branch main --days 30
```

## Test

```bash
uv run pytest
```
