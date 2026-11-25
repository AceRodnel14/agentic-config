---
trigger: glob
globs: "**/*.tf, **/*.tfvars, **/.terraform.lock.hcl"
---

# OpenTofu / Terraform standards

Personal/homelab work uses OpenTofu (`tofu`). Work projects may use Terraform; keep
code compatible with both unless a feature needs one of them.

## State
- Remote state in GitLab-managed state (HTTP backend), one state per environment and stack.
- Credentials come from CI variables or environment, never from `.tf` files.

```hcl
terraform {
  backend "http" {} # address/lock_address/username/password supplied by CI or -backend-config
}
```

## Layout
- `modules/<name>/` for reusable modules (`main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `README.md`).
- `envs/<env>/` (or `stacks/<stack>/<env>/`) for root modules that call them.
- Pin provider versions in `versions.tf` and commit `.terraform.lock.hcl`.

## Conventions (defaults until the user sets their own)
- Names: lowercase `snake_case` for resources and variables; cloud resource names
  `<project>-<env>-<component>`.
- Tags/labels on everything taggable, via provider `default_tags` where available:
  `project`, `environment`, `owner`, `managed_by = "opentofu"`, `repository`.
- No hard-coded account IDs, regions or secrets; use variables and data sources.

## Workflow
- `tofu fmt -check`, `tofu validate`, and `tflint` must pass.
- Run `plan` and attach the summary to the MR; `apply` happens only from CI or with
  the user's explicit approval.
