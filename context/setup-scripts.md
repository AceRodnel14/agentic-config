# setup-scripts
_Last checkpoint: 2026-12-31_

## Session summary

Windows WSL2 setup wizard and Linux developer-environment scripts. The entry
point is `create-wsl.ps1` on Windows, or `scripts/provision.sh` in an existing WSL
instance. Shared shell configuration is under `templates/`. Use the wizard's
preview mode before testing real provisioning. On Linux or WSL, run
`./tests/test_provision.sh` and `./manual_cicd_lint.sh`.

## Purpose

Set up reproducible developer environments and provide maintenance helpers for
runtime updates, optional tools, and migration from Bash to Zsh.

## Stack and layout

- `create-wsl.ps1` creates and bootstraps the WSL instance.
- `scripts/provision.sh` configures the Linux environment.
- `scripts/update.sh`, `scripts/install-tools.sh`, and
  `scripts/migrate-bash-to-zsh.sh` handle targeted maintenance.
- `templates/` contains portable shell configuration and automatic virtualenv hooks.

## How to build, test, run

- Run `./tests/test_provision.sh` for the Linux scripts and templates.
- Run `./manual_cicd_lint.sh` for the container-based CI lint jobs.
- Use a disposable WSL instance for end-to-end provisioning. Check the current
  README for the Windows invocation and preview flags.

## Deploy target

- Windows PowerShell hosts the WSL wizard. Linux, WSL, and Raspberry Pi environments
  use the applicable shell helpers directly.
- GitLab is the source repository. Shared CI maintains the GitHub mirror.

## Conventions

- Preserve preview behavior and distinguish it from commands that alter installed machines.
- Keep templates portable across the Bash, Zsh, and distribution variants they document.

## Decisions and rationale

- Native Docker and PlatformIO are optional. Python tooling uses uv with automatic
  virtual environment selection.
- The migration script backs up the existing shell configuration before switching shells.

## Current work

- Main is at `0.4.0` (standalone Linux/VM/miniPC provisioning, Incus/KVM + `virt-manager`, hardened OpenSSH, custom CA trust, `scripts/verify.sh` / `verify-setup`, and OpenTofu installation support).

## Gotchas

- Custom WSL instance names and storage paths require a compatible WSL version.
- Use the repository tests for shell changes and a disposable instance for changes
  that install packages or modify WSL state.
