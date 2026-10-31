# Discord and Microsoft Teams (Workflows) webhooks from Go
_Updated: 2026-10-29 · Status: adopted (certifire, 2026-10-29) · Repos: certifire (per-user expiry reminders)_

## Question
An app sends notifications to per-user webhooks, Discord and/or Microsoft Teams, from a
Go backend with stdlib `net/http` only (no SDK). As of late 2026:
- Discord incoming webhook: URL format to validate, minimal payload (`content` vs
  `embeds`), rate limits, response codes, how to send a test message.
- Teams: what is left of Office 365 Connectors / Incoming Webhook, the Workflows
  (Power Automate) "webhook request is received" URL, payload envelope, URL pattern,
  response codes, gotchas.
- URL validation that stops the feature being used as an SSRF proxy (https only,
  fixed host allowlist), and a "Send test" flow.
Constraints: self-hosted, amd64+arm64, static binary, URLs are secrets (never logged,
never in repos).

## Recommendation
- **One small package, stdlib only**: `Validate(kind, raw) (*url.URL, error)`,
  `Send(ctx, u, payload) error`, two payload builders. A shared `http.Client` with a 10 s
  timeout and **redirects disabled** (`CheckRedirect` returns `http.ErrUseLastResponse`).
  Response body read capped (`io.LimitReader`, 4 KiB). Spiked, tests pass, arm64 builds.
- **Discord**: POST JSON with one embed (`title`, `description`, `color`), `username`
  override, and `allowed_mentions: {"parse": []}` so cert names can never ping anyone.
  Success is `204 No Content` (or `200` with `?wait=true`).
- **Teams**: only Workflows URLs (`*.environment.api.powerplatform.com`). Office 365
  Connector URLs (`*.webhook.office.com`) stopped working in May 2026 and legacy
  Power Automate `*.logic.azure.com` trigger URLs were retired 2025-11-30: reject both
  with a "re-copy the URL from the Workflows app" message. Payload is the
  `{"type":"message","attachments":[{adaptive card}]}` envelope. Success is `202 Accepted`,
  which **only means the flow was queued**, not that a message was posted.
- **Allowlist (server side, exact)**:

  | Provider | Scheme/port | Host (case-insensitive) | Path | Query |
  |---|---|---|---|---|
  | Discord | `https`, no port or `443` | `discord.com`; also accept `discordapp.com`, `ptb.discord.com`, `canary.discord.com` and **rewrite them to `discord.com` on save** | `^/api(/v\d+)?/webhooks/\d{17,20}/[A-Za-z0-9_-]{60,100}$` | none, or only `thread_id` (digits) |
  | Teams (Workflows) | `https`, no port or `443` | ends with `.environment.api.powerplatform.com`, with at least one label before it | starts with `/powerautomate/` (observed full path: `/powerautomate/automations/direct/workflows/<32 hex>/triggers/manual/paths/invoke`) | must contain `sig` (also seen: `api-version`, `sp`, `sv`) |
  | Rejected with a hint | | `*.webhook.office.com`, `outlook.office.com` (O365 connectors, retired), `*.logic.azure.com` (legacy flow URLs, retired) | | |

  Also reject: userinfo (`user:pw@`), fragments, opaque URLs, length > 2048, any other
  host. Store the normalised `u.String()`. With fixed public hosts there is no need for
  an IP-range dialer guard; add one only if the allowlist is ever opened up.
- **Secrets**: the whole URL is the credential (Discord token in the path, Teams `sig` in
  the query). Never log it; log `scheme://host/…` only. Show it masked in the UI after
  save. Treat it like other per-user secrets at rest (the app decides whether it can use
  per-user encryption, since reminders run without a logged-in user).
- **"Send test" flow**: a button per saved webhook calls `POST /api/webhooks/{id}/test`
  (authenticated, CSRF-protected, rate-limited per user, e.g. 1 per 10 s). The server
  re-validates the stored URL, sends a fixed test payload ("CertiFire test message:
  reminders for <user> will arrive here"), and returns the outcome:
  - Discord 204: "Delivered". 401/404 (`Unknown Webhook`, code 10015; `Invalid Webhook
    Token`, code 50027): "Webhook deleted or URL wrong"; mark the webhook broken and stop
    using it (Discord asks callers to stop on 404). 429: show retry time.
  - Teams 202: "Accepted by Teams Workflows. If nothing appears in the channel within a
    minute, open the workflow's run history." (no delivery confirmation is possible).
    401/403: "URL signature invalid or flow requires sign-in (use the 'Anyone' webhook
    template)". 404: "Flow deleted or turned off".
  Optional for Discord only: `GET` the webhook URL (Get Webhook with Token) validates the
  token without posting. Not needed if "Send test" exists.
- **Retry policy for the reminder job**: 2xx = done (record threshold as sent). 429 = wait
  `Retry-After` / `retry_after` (float seconds) and retry. 5xx / network error = retry
  with backoff on the next tick. Reviewer addition (adopted): honour `Retry-After` only up
  to 60 s; if it asks for longer, give up and retry on the next run. Other 4xx = permanent: record, flag the webhook as
  broken in the UI, don't hammer (Discord counts 401/403/429 toward its
  10,000-per-10-min invalid-request IP ban). One message per cert per threshold keeps
  well under both providers' limits; send sequentially per webhook.

### Example payloads
Discord (`POST https://discord.com/api/webhooks/<id>/<token>`, `Content-Type: application/json`):
```json
{
  "username": "CertiFire",
  "allowed_mentions": { "parse": [] },
  "embeds": [{
    "title": "Certificate expires in 3 days",
    "description": "**<cert-name>** (`<host>.<domain>`) expires on 2026-11-01 (UTC).",
    "color": 15105570
  }]
}
```
Plain alternative: `{"content": "...", "allowed_mentions": {"parse": []}}` (`content` max
2000 chars). Embed limits: title 256, description 4096, 10 embeds, 6000 chars total.

Teams Workflows (`POST https://<env>.<nn>.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/<id>/triggers/manual/paths/invoke?api-version=1&sp=...&sv=1.0&sig=<sig>`):
```json
{
  "type": "message",
  "attachments": [{
    "contentType": "application/vnd.microsoft.card.adaptive",
    "contentUrl": null,
    "content": {
      "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
      "type": "AdaptiveCard",
      "version": "1.4",
      "body": [
        { "type": "TextBlock", "text": "Certificate expires in 3 days", "weight": "Bolder", "size": "Medium", "wrap": true },
        { "type": "TextBlock", "text": "<cert-name> (<host>.<domain>) expires on 2026-11-01 (UTC).", "wrap": true }
      ]
    }
  }]
}
```
Use Adaptive Card text (basic Markdown), no HTML, no `Action.Submit`/HttpPost buttons;
keep it well under 28 KB.

## Alternatives considered
- **Third-party Go libraries** (`disgoorg/disgo`, `bwmarrin/discordgo`, `goteamsnotify`,
  shoutrrr): extra dependencies for two JSON POSTs; standards prefer stdlib. Rejected.
- **Teams via a bot / Graph API** (notification bot, `chatMessage` send): needs an Entra
  app registration, Bot Framework, tenant consent. Far too heavy for self-hosted
  reminders. Rejected.
- **MessageCard (legacy O365 connector card) to Workflows**: Workflows accepts it, but it
  is the legacy format and button actions don't render. Adaptive Card is the documented
  default. Not chosen.
- **Teams `{"text": "..."}` body** (shown in the Teams "Create an Incoming Webhook" page):
  only works if the user builds a custom flow that reads `text`; the standard "Send
  webhook alerts to a channel" template iterates `attachments` and the run fails. Not
  chosen.
- **Open URL field + private-IP dialer guard** (generic webhooks): broader SSRF surface,
  DNS-rebinding concerns, not requested. Rejected for now; fixed allowlist instead.

## Evidence
Sources (fetched 2026-10-29):
- Discord Execute Webhook: `POST /webhooks/{id}/{token}`, `wait`/`thread_id`/`with_components`
  query params, `content` ≤ 2000, `embeds` ≤ 10, `allowed_mentions`, one of
  content/embeds/components/file/poll required, `204` (or message object with `wait=true`):
  https://docs.discord.com/developers/resources/webhook
- Discord rate limits: `X-RateLimit-*` headers, 429 body `{message, retry_after (float), global, code}`,
  `Retry-After` header, 50 req/s global per bot or per IP when unauthenticated, 10,000
  invalid (401/403/429) requests per 10 min per IP → temporary Cloudflare ban, webhooks are
  a top-level resource for per-route limits, "if a webhook returns a 404, stop using it":
  https://docs.discord.com/developers/topics/rate-limits
- O365 connectors retirement timeline (final: disable rollout 2026-05-18, completes
  2026-05-22, "Office 365 Connectors will no longer function"; Workflows posts as the
  Flow bot, no custom name/icon; MessageCard HttpPost buttons unsupported):
  https://devblogs.microsoft.com/microsoft365dev/retirement-of-office-365-connectors-within-microsoft-teams/
- Teams webhooks overview and "Create an Incoming Webhook" (Workflows templates, 28 KB
  message limit, >4 requests/s throttled, Workflows owned by users and can orphan,
  private-channel flow-bot posting limits):
  https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/what-are-webhooks-and-connectors ·
  https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook
- "When a Teams webhook request is received" trigger: envelope `type: "message"` +
  `attachments[].contentType = application/vnd.microsoft.card.adaptive`, `contentUrl: null`,
  POST only, auth types "Anyone" (no token header, else it fails) vs tenant users (OAuth
  token required), throttling 4,500 / 45,000 invoke calls per 5 min by perf profile:
  https://learn.microsoft.com/en-us/connectors/teams/
- Creating Workflows webhooks (templates "Send webhook alerts to a channel/chat", no
  premium licence needed): https://support.microsoft.com/en-us/office/create-incoming-webhooks-with-workflows-for-microsoft-teams-8ae491c7-0394-4861-ba59-055e33f75498
- Power Automate trigger URLs moved from `logic.azure.com` to
  `<envid>.<nn>.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/…`,
  old URLs retired 2025-11-30 (secondary sources, no Microsoft Learn page with the full
  pattern found): https://blog.topedia.com/2025/10/http-and-teams-webhook-trigger-urls-must-be-updated-in-power-automate-and-copilot-studio-agent-flows/ ·
  https://nishantrana.me/2025/11/12/how-to-identify-and-update-power-automate-http-request-trigger-flows-before-november-2025/ ·
  https://learn.microsoft.com/en-us/answers/questions/5616429/power-automate-http-triggers-url-domain-change
- 202 does not mean posted; failures only visible in the flow run history (community,
  incl. a Microsoft reply): https://techcommunity.microsoft.com/discussions/teamsdeveloper/error-while-running-teams-workflow-for-sending-message-to-a-channel-by-triggerin/4205029

Spike (Go 1.26.7, stdlib only, throwaway module in the session scratchpad, no real
webhooks): `Validate` table test (16 cases: valid Discord incl. discordapp/v10/thread_id,
valid Teams; rejected http, look-alike host `discord.com.evil.example`, userinfo, port
8443, extra path, unexpected query `wait`, IP literal, Teams without `sig`,
`logic.azure.com`, bare `environment.api.powerplatform.com`, `webhook.office.com`, host
smuggled in query) and `Send` against `httptest.NewTLSServer` (204, 202, 429 with
`Retry-After: 1.5` parsed, 404 → permanent, 302 → returned as-is, not followed):
```
$ go vet ./... && go test -v ./...
--- PASS: TestValidate (0.00s)
--- PASS: TestSend (0.02s)
ok   spike/webhook
$ GOARCH=arm64 CGO_ENABLED=0 go build ./... && echo arm64-ok
arm64-ok
```
Core of the client:
```go
var Client = &http.Client{
	Timeout:       10 * time.Second,
	CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
}
```
Note: Go's `url.Error` includes the full URL; wrap errors so the token/`sig` never
reaches logs (`fmt.Errorf("post to %s: %w", redacted, errors.Unwrap(err))`).

## Risks and open questions
- **Teams URL pattern is from secondary sources and observed URLs**, not a Microsoft
  spec. The host suffix `.environment.api.powerplatform.com` is solid; the path is
  checked by prefix only. If Microsoft moves again (sovereign clouds such as GCC use
  other hosts), the allowlist needs a new entry. Verify against one real URL before
  release.
- **Teams gives no delivery confirmation** (202 = queued). Wrong template, flow turned
  off later, orphaned flow (owner left), or bot posting blocked in the channel all fail
  silently. The UI must say so. Templates that require sign-in ("from specific people /
  people in my org") need an OAuth token: unsupported; tell users to use the "Anyone"
  template ("Send webhook alerts to a channel").
- Workflows posts as the Flow bot ("<user> via Workflows"); no custom name or icon.
- Exact Teams status codes for a disabled/deleted flow or a bad `sig` were not tested
  (no real URL); treat any non-429 4xx as permanent and show the body (trimmed).
- Discord token length is not documented; the regex allows 60-100 chars of
  `[A-Za-z0-9_-]` (observed ~68). Loosen if a valid URL is ever rejected.
- Discord `discordapp.com` is legacy; rewriting to `discord.com` avoids redirects (which
  the client refuses).

## Proposed standard (for `standards/go.md` or `apps.md`; recommendation adopted for certifire 2026-10-29 with the reviewer's two additions marked below; standards files not edited)
```
## Outbound webhooks (Discord, Teams)
- stdlib `net/http` only. One shared client: 10 s timeout, redirects disabled, response
  body read capped.
- Validate on save and before every send: https, port 443, no userinfo, fixed host
  allowlist per provider (Discord: discord.com, legacy variants rewritten to it; Teams:
  *.environment.api.powerplatform.com Workflows URLs only). Never accept arbitrary hosts.
- Webhook URLs are secrets: never log or echo them (log scheme://host/… only); mask in UI.
  Wrap HTTP client errors so the URL inside `*url.Error` never reaches logs
  (reviewer addition).
- Discord: embeds + `allowed_mentions: {"parse": []}`. Teams: Adaptive Card in the
  `type: message` / `attachments` envelope. 2xx done; 429 honour Retry-After capped at
  60 s, longer means give up until the next run (reviewer addition); 5xx retry;
  other 4xx mark broken.
- Provide a "Send test" action; for Teams explain that 202 only means queued.
```
