# cold-storage
_Last checkpoint: 2026-12-31_

## Session summary

Single-stack OpenTofu / Terraform repository for archiving a large media library into Amazon S3
Glacier Deep Archive in `us-west-2`, paired with a monthly AWS Budget Discord alert Lambda and
an account-wide AWS Organizations AI services opt-out policy. State is stored in GitLab-managed
HTTP backend (`providers.tf`). Initialize once with `./scripts/tofu.sh init`, then run `tofu
plan` / `tofu apply` from the repo root. Keep real project IDs, usernames, webhook URLs, and
`secrets/gitlab.env` out of the public GitHub mirror.

## Purpose
Provisions private S3 Glacier Deep Archive storage, an upload-only IAM user
(`media-archive-uploader`, no delete/get/restore/console/key-in-state permissions), a monthly
AWS Budget → SNS → Python 3.12 stdlib Lambda → Discord alert pipeline, and an optional
account-wide `AISERVICES_OPT_OUT_POLICY`.

## Stack and layout
- `providers.tf`, `main.tf`, `variables.tf`, `outputs.tf`: OpenTofu/Terraform config, GitLab HTTP
  backend, AWS provider (`us-west-2`), client upload tuning outputs (`256MB` chunk, `4` concurrent).
- `s3.tf`, `iam.tf`, `budget_discord.tf`, `ai_opt_out.tf`, `lambda/discord_notifier.py`.
- `scripts/tofu.sh` (backend init wrapper reading `secrets/gitlab.env`), `scripts/mint-uploader-key.sh`.
- `.gitlab-ci.yml`: `lint_infra` + `sync_to_github_remove_sensitive` (`.substitute.sh`, `gitignore`).

## How to build, test, run
- Validate: `tofu fmt -check -recursive -diff`, `tofu init -backend=false && tofu validate`,
  `shellcheck scripts/*.sh`, `uvx ruff check lambda/`.
- Apply: `./scripts/tofu.sh init` (or `-reconfigure`), then `tofu plan` / `tofu apply`.

## Deploy target
AWS `us-west-2` via OpenTofu with GitLab-managed HTTP state. Mirrored to GitHub with sensitive
value scrubbing (`terraform.tfvars` and `secrets/` excluded via `gitignore`).

## Conventions
- Never store IAM access keys in OpenTofu state; mint/rotate via `scripts/mint-uploader-key.sh`.
- Keep `.substitute` off-limits to AI agents; use placeholders in tracked examples.

## Current work
- Main is at `0.2.0` (Glacier Deep Archive stack, Discord budget Lambda, and AWS Organizations AI opt-out policy).

## Gotchas
- `tofu init` can succeed on a GitLab HTTP `404` (empty state), then fail on `tofu plan` lock if
  the numeric GitLab Project ID, username, `api` PAT scope, or **Infrastructure** project setting
  is wrong; fix and run `./scripts/tofu.sh init -reconfigure`.
