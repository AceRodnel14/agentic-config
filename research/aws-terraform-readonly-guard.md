# AWS CLI and Terraform read-only rules for an agent guard
_Updated: 2026-11-17 · Status: adopted (terragrunt rule not adopted, user decision) · Repos: work plugin marketplace (work-std)_

## Question
How to let a coding agent inspect AWS and Terraform (read-only) while the guard and IAM make
mutation and secret reads impossible; plus minimal DevOps standards (shell, Dockerfile, CI,
secrets) and what the aitmpl.com catalog offers.

## Recommendation
1. **IAM is the real control**: a dedicated read-only role/profile for agents (SSO permission set).
   `ReadOnlyAccess` can read data (S3 objects, DynamoDB items, SSM parameters via `ssm:Get*`) but not
   `secretsmanager:GetSecretValue`, `kms:Decrypt`, `lambda:InvokeFunction`. `ViewOnlyAccess` is
   metadata-only (List/Describe/Get/View/Lookup, no resource content). `SecurityAudit` is for
   security review, not general inspection. Default: `ViewOnlyAccess`; `ReadOnlyAccess` only when
   data reads are needed. Add an explicit-deny customer policy for `ssm:GetParameter*` with
   decryption keys and `s3:GetObject` on sensitive buckets if ReadOnlyAccess is used.
2. **Guard = default-deny allowlist for `aws`**: after the service, the operation must start with
   `describe-`, `list-`, `get-`, `batch-get-`, `lookup-`, `head-`, `filter-`, `search-`, minus a
   secret/credential denylist; `s3` only `ls`; `sts` only `get-caller-identity`/`get-access-key-info`;
   `configure` only `list|get|list-profiles`. Deny `--endpoint-url`, `AWS_ENDPOINT_URL*`
   (redirects signed requests to any host), `--with-decryption`, `--include-value(s)`, `--no-verify-ssl`.
   `--profile` stays allowed (user names it; guard cannot judge it, IAM does).
3. **Guard = default-deny allowlist for `terraform`/`tofu`**: allow fmt, validate, version,
   providers, graph, get, `init` (not `-migrate-state`/`-force-copy`), `plan` only with `-lock=false`,
   `show`/`output` without `-json`/`-raw`, `state list|show`, `workspace list|show`. Everything else
   denied (apply, destroy, import, refresh, taint, untaint, state mv/rm/push/pull/replace-provider,
   force-unlock, workspace new/delete/select, test, console, login). `terragrunt`: deny all but
   `hclfmt`/`--version` (hooks run arbitrary commands; backend bootstrap can create resources).
4. `plan` stays "only when the user asks": the guard cannot know intent; the standard says so.
   Rationale: plan refreshes against the live account, executes provider and `data "external"`
   code locally, writes a lock object (hence `-lock=false` with a read-only role), and its output and
   `-out` file contain sensitive values in cleartext.
5. Static checks: `tflint` (MPL-2.0), `shellcheck`, `hadolint`; `trivy config` rather than tfsec
   (tfsec is archived into Trivy). checkov (Apache-2.0) only if the team wants it.

## Alternatives considered
- Claude Code `permissions.allow: ["Bash(aws * describe-*)"]`: glob matching on the raw string,
  trivially bypassed by option order and chaining; fine as a convenience, not as a control.
- AI-judged guard (aitmpl `ai-bash-guard`, type:agent haiku): non-deterministic, costs a model call
  per command; rejected for a safety net.
- aitmpl `subagent-read-only-guard.py` (MIT): good shell-parsing allowlist idea (only subagents, only
  coreutils/git, no aws/terraform); not reusable as-is.
- Denylist-only for aws (block `put-|delete-|create-`...): misses `lambda invoke`, `s3 cp`, `ssm send-command`,
  `kms decrypt`; allowlist is shorter and fails closed.

## Evidence
- ReadOnlyAccess policy JSON (fetched, grep): has `ssm:Get*`, `s3:Get*`, `s3:List*`, `secretsmanager:Describe*`,
  `secretsmanager:GetResourcePolicy`, `secretsmanager:List*`, `kms:Describe*|Get*|List*`, `lambda:Get*|List*`,
  `ecr:Get*` (includes GetAuthorizationToken), `dynamodb:GetItem/Query/Scan`, `sts:GetCallerIdentity|GetSessionToken|GetAccessKeyInfo`;
  no `GetSecretValue`, `Decrypt`, `InvokeFunction`. https://docs.aws.amazon.com/aws-managed-policy/latest/reference/ReadOnlyAccess.html
- Job-function doc: "This user will also have access to read data in storage services like Amazon S3 buckets and Amazon DynamoDB tables";
  ViewOnlyAccess: "cannot read resource content". https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_job-functions.html
- `ssm get-parameter`: `--with-decryption` returns decrypted SecureString; GetParameters/GetParameterHistory/GetParametersByPath
  are authorized separately. https://docs.aws.amazon.com/cli/latest/reference/ssm/get-parameter.html
- `aws configure` subcommands: add-model, agent-toolkit, export-credentials, get, import, list, list-profiles, mfa-login, set, sso, sso-session;
  bare `configure` writes `~/.aws/credentials`. https://docs.aws.amazon.com/cli/latest/reference/configure/
- Global option `--endpoint-url` overrides the service URL. (same ssm page, "Global Options")
- S3 backend: state read needs `s3:ListBucket` + `s3:GetObject`; `use_lockfile` needs Get/Put/DeleteObject on `<key>.tflock`.
  https://developer.hashicorp.com/terraform/language/backend/s3
- `terraform plan`: `-lock=false`, `-refresh=false`, `-out` ("sensitive data saved in cleartext"), `-generate-config-out` writes files.
  https://developer.hashicorp.com/terraform/cli/commands/plan
- `terraform test` "creates real infrastructure". https://developer.hashicorp.com/terraform/cli/commands/test
- `terraform refresh` deprecated, writes state. https://developer.hashicorp.com/terraform/cli/commands/refresh
- `init`: `-backend=false`, `-migrate-state`, `-force-copy`, `-lockfile=readonly`. https://developer.hashicorp.com/terraform/cli/commands/init
- `external` data source runs a local program at plan time (secondary sources: Atlantis security docs quoted at
  https://vicevirus.github.io/posts/terraform-runner-risks-2026 ; https://www.trackr.live/2026/07/27/terraform-plan-rce-ci-runner-detection/).
- Terragrunt backend bootstrap is opt-in in current docs (`--backend-bootstrap`), older versions auto-created the bucket;
  `disable_init` semantics changed. https://docs.terragrunt.com/features/state-backend/
- Bitbucket Pipelines OIDC to AWS (`oidc: true`, `BITBUCKET_STEP_OIDC_TOKEN`, restrict trust on `sub`):
  https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/
- Licences / latest (GitHub API, 2026-11-17): tflint MPL-2.0 v0.66.0; checkov Apache-2.0 3.4.5; trivy Apache-2.0 v0.76.2;
  hadolint GPL-3.0 v2.15.1; shellcheck GPL-3.0 v0.11.0; terragrunt MIT v1.2.2; OpenTofu MPL-2.0 v1.13.9; Terraform BUSL-1.1 v1.17.2;
  aws-cli Apache-2.0; tfsec archived into Trivy https://github.com/aquasecurity/tfsec
- Spike (scratch, OpenTofu 1.13.2, local backend, `terraform_data`): `tofu plan -refresh-only -out=p.tfplan` left the state
  file hash unchanged (plan modes never write state; only apply does). Guard rule functions (below) tested with 73 cases
  (20 allow, 53 deny): 0 failures after fixing `filter-` and env-prefix endpoint override.
- aitmpl catalog (github.com/davila7/claude-code-templates, MIT, v1.29.7; ~1,994 components, per README/site; cloned and listed
  `cli-tool/components`): relevant items, all judged "do not adopt":
  - agents `terraform-iac-reviewer`, `terraform-specialist`, `terraform-engineer`, `terragrunt-expert`, `devops-engineer`,
    `shell-scripting-pro`, `golang-pro`: generic prompt text, tools include Write/Bash with no apply guard, duplicate what our
    devops/developer agents and standards already say. Ideas only (rollback/blast-radius sections already in devops.md).
  - agent `read-only-auditor`: frontmatter hooks block Write/Edit/Bash; tools Read/Grep/Glob. Fine pattern for an optional
    review agent, not needed.
  - settings `permissions/read-only-mode.json`: denies Edit/Write/Bash; too blunt. `deny-sensitive-files.json`: denies Read of
    `.env`, `secrets/**`; a sensible 4-line addition for the user's own settings, not the plugin.
  - settings `global/aws-credentials.json`: Bedrock credential refresh; irrelevant.
  - hooks `security/dangerous-command-blocker.py` (regex, rm/dd/mkfs, no aws/terraform), `shell-wrapper-guard.sh`, `secret-scanner.py`
    (AKIA patterns; PostToolUse-style scanner), `ai-bash-guard` (LLM judge), `subagent-read-only-guard.py` (subagent-only
    allowlist): none covers aws/terraform; our guard.py already parses tokens better. Secret-scanner patterns are a possible later idea.
  - MCP `terraform` (hashicorp/terraform-mcp-server, registry lookups): not needed; extra container.
  - skills `terraform-specialist`, `senior-devops`, `aws-serverless`: long generic playbooks; no.
  - No aws-cli read-only guard or permission set exists in the catalog.

## Guard code (tested; drop into guard.py, call from command_violation with the tokens)
```python
AWS_VALUE_OPTS = {
    "--profile",
    "--region",
    "--output",
    "--query",
    "--ca-bundle",
    "--color",
    "--cli-read-timeout",
    "--cli-connect-timeout",
    "--cli-binary-format",
    "--cli-error-format",
    "--cli-input-json",
    "--cli-input-yaml",
    "--endpoint-url",
}
AWS_READ_PREFIX = ("describe-", "list-", "get-", "batch-get-", "lookup-", "head-", "filter-", "search-")
AWS_SECRET_OP = re.compile(r"secret-value|password|token|credential|decrypt|private|access-details|signed|presign")
AWS_DENY_OPS = {("s3api", "get-object"), ("s3api", "get-object-torrent"), ("lambda", "get-function")}
AWS_DENY_FLAGS = ("--with-decryption", "--include-value", "--endpoint-url", "--no-verify-ssl", "--cli-auto-prompt")


def aws_violation(args):  # args = every token except the word `aws` (so AWS_ENDPOINT_URL=... prefixes are seen)
    if any(a.startswith("AWS_ENDPOINT_URL") for a in args):
        return "no endpoint override"
    if any(a.startswith(AWS_DENY_FLAGS) for a in args):
        return "flag can return secrets or redirect requests"
    words, it = [], iter(args)
    for a in it:
        if a in AWS_VALUE_OPTS:
            next(it, "")
        elif not a.startswith("-"):
            words.append(a)
    if not words or words[-1] == "help" or "--help" in args:
        return ""
    svc, op = words[0], (words[1] if len(words) > 1 else "")
    if svc == "configure":
        return "" if op in {"list", "get", "list-profiles"} else "aws configure: only list/get/list-profiles"
    if svc == "sts":
        return "" if op in {"get-caller-identity", "get-access-key-info"} else "aws sts: only get-caller-identity"
    if svc == "s3":
        return "" if op == "ls" else "aws s3: only ls"
    if (svc, op) in AWS_DENY_OPS or AWS_SECRET_OP.search(op):
        return "returns secrets, credentials or object data"
    return "" if op.startswith(AWS_READ_PREFIX) else "not a read-only operation"
```
Terraform side: see the Recommendation (allowlist by first non-option word; `plan` requires the exact token `-lock=false`;
`show`/`output` deny `-json`/`-raw`; `state` and `workspace` allow only `list|show`; `init` denies `-migrate-state`/`-force-copy`;
`terragrunt` allow only `hclfmt`, `--version`). Full tested file was a scratch spike; re-derive from the list above.

## Risks and open questions
- Guard is a safety net: scripts, boto3, `aws` via variables, `make` targets calling terraform are not seen. IAM must back it.
- `get-*` ops can still return sensitive config (Lambda env vars via `get-function-configuration`, ECS task-definition
  environment, EC2 user data, CodeBuild env): not blockable by name; rely on core.md "no secrets in chat" and IAM deny.
- SSM SecureString under the default AWS-managed key may be readable by a principal holding only `ssm:Get*` (not verified
  here); verify in the work account before relying on ReadOnlyAccess.
- `-lock=false` on plan can race a concurrent apply (stale view); acceptable for a human-reviewed plan.
- Requires `-lock=false` so a read-only role works; if the repo's backend is not S3 (e.g. HCP/TFE), plan semantics differ
  (remote runs; speculative plans execute on their runners).
- Would change: if the user's role is truly ViewOnlyAccess with no state-bucket access, plan will fail and the user runs it.
- Bitbucket Pipelines syntax not verified from the official reference (page is JS-rendered; fetch returned no body).
