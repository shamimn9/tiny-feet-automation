# Security and repository hygiene

## Never commit secrets

The `.gitignore` excludes local environment files, OAuth client secrets, OAuth tokens, API keys, private keys and generated runtime artifacts.

If a credential is committed:
1. Revoke or rotate it with the provider immediately.
2. Remove it from the working tree.
3. Rewrite repository history before making the repository public.
4. Check forks, clones, logs and CI artifacts.

## Recommended repository visibility

Start with a **private** repository. Make it public only after reviewing every tracked file and confirming there are no personal details, credentials, private URLs or licensed assets.

## Publishing controls

Use `python -m viralurdu.tinyfeets_pipeline run --dry-run` for tests. A regular `run` can publish when the persistent auto-publish flag is enabled. Disable unattended publishing before development or debugging.
