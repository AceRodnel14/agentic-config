# Self-signed TLS certs that Chrome (and MV3 extensions) accept
_Updated: 2026-10-29 · Status: mixed: "if the server cert can change" adopted (without nameConstraints, for certifire); client-only proposed · Repos: chrome-extensions (extension fetch to an internal service), kubernetes-manifests (shared Traefik cert), certifire (cert generator)_

## Question
Internal services sit behind Traefik with one self-signed cert whose SAN is only
`DNS:*.<domain>, DNS:<domain>`, where `<domain>` is a single-label name (no dot, e.g. a
private TLD). Chrome, and an MV3 extension's service-worker `fetch()`, fail against it.
We keep a **self-signed** cert (no private CA) and list each host explicitly in the SAN.
Which X.509 extensions and which trust settings make Chrome accept it? Does an extension
service worker behave like a page? What validity is allowed? How does this work on Windows?

Scope update (same day): the shared wildcard cert stays unchanged, so the server cert
cannot change. Which client-only options make Chrome accept it?

## Recommendation (cert unchanged, client-only)
_Status: proposed._

- **Trusting the wildcard cert is not enough.** Imported into NSS with any flags, Chrome
  still fails with `ERR_CERT_COMMON_NAME_INVALID` for `<host>.<domain>`, for a page load and
  for an extension service-worker `fetch()` alike (see the table below).
- **`--ignore-certificate-errors-spki-list=<base64 sha256 of the SPKI>` works.** The page
  and the MV3 SW `fetch()` both succeed. No NSS import is needed, and a host whose cert has a
  different key still fails (control: `ERR_CERT_AUTHORITY_INVALID`). Conditions:
  - It only takes effect together with `--user-data-dir=<profile dir>` (source gate below;
    on a normal install, pass the usual profile path explicitly).
  - Flags apply only when the browser process starts. If Chrome is already running, a new
    launch hands off to that process and the flag is ignored. Quit all windows first.
  - On every start, a dismissible infobar says "You are using an unsupported command-line
    flag: --ignore-certificate-errors-spki-list=… Stability and security will suffer."
    The policy `CommandLineFlagSecurityWarningsEnabled = false` (Chrome 76+, all desktop
    platforms) suppresses it.
  - It ignores **all** cert errors (name, expiry, trust) for any server presenting that
    key. With a shared wildcard key, that means every internal host and any impostor that
    holds the key. It is scoped to the key, not to a host.
  ```bash
  openssl x509 -in <domain>.crt -noout -pubkey | openssl pkey -pubin -outform der \
    | openssl dgst -sha256 -binary | base64
  google-chrome --user-data-dir="$HOME/.config/google-chrome" \
    --ignore-certificate-errors-spki-list=<hash>
  ```
  On Windows, put the same two flags in the shortcut target (`chrome.exe` / `msedge.exe`).
  The profile dir is `%LOCALAPPDATA%\Google\Chrome\User Data` (Edge:
  `%LOCALAPPDATA%\Microsoft\Edge\User Data`). The flag lives in Chromium's network service,
  so Edge and Brave inherit it (not tested on Windows).
- **Policy:** no Chrome Enterprise policy auto-accepts a cert per host or per SPKI.
  `SSLErrorOverrideAllowedForOrigins` only allows clicking through the interstitial, and
  extension fetches never get one. `CACertificates`/the OS trust store only add trust, and
  the name mismatch remains. A policy can hide the flag warning
  (`CommandLineFlagSecurityWarningsEnabled`), but it cannot set the flag itself.
- The proper fix is still server-side (explicit SANs, below), whenever that becomes possible.

## Recommendation (if the server cert can change)
_Status: adopted 2026-10-29 by the reviewer for certifire, **without `nameConstraints`**
(the `nameConstraints` line in step 2 is not part of the adopted profile; it stays a
tested, optional hardening)._

1. **Wildcards under a single-label domain never work in Chrome** (or curl/OpenSSL), even
   when trusted: `ERR_CERT_COMMON_NAME_INVALID`. Chrome treats the unknown last label as a
   registry, and `*.<tld>` is refused the same way `*.com` is. List every host as
   `DNS.n = <host>.<domain>`. A wildcard under a two-label name (`*.lab.<domain>`) is fine.
2. Use this `[ v3_req ]`. It works with every NSS trust flag combination tested, and it
   is a root cert, so Windows "Trusted Root" and Apple's "full trust" also apply.
   `nameConstraints` limits the damage if the key leaks: certs it signs for any name
   outside `<domain>` are rejected (tested). Not adopted (see status above): the adopted
   profile is this block without the `nameConstraints` line.
   ```ini
   [ v3_req ]
   subjectAltName    = @alt_names
   basicConstraints  = critical, CA:TRUE, pathlen:0
   keyUsage          = critical, digitalSignature, keyEncipherment, keyCertSign
   extendedKeyUsage  = serverAuth
   nameConstraints   = critical, permitted;DNS:<domain>
   subjectKeyIdentifier = hash

   [ alt_names ]
   DNS.1 = <host1>.<domain>
   DNS.2 = <host2>.<domain>
   DNS.3 = <domain>
   ```
3. **Do not use `basicConstraints = CA:FALSE`** (or a `keyUsage` without `keyCertSign`)
   unless every client imports the cert as a trusted *peer*. Imported as a CA (`C` flag,
   which is what "trust this certificate for identifying websites" means), Chrome rejects
   it with `ERR_CERT_INVALID`. Chrome builds the path as cert → itself-as-anchor and
   enforces anchor constraints, so the anchor must not say `CA:FALSE`.
4. Linux (Chrome reads the NSS db `~/.pki/nssdb`; restart Chrome after changes):
   ```bash
   certutil -d sql:$HOME/.pki/nssdb -N --empty-password      # only if the db does not exist yet
   certutil -d sql:$HOME/.pki/nssdb -A -n "<domain> self-signed" -t "C,," -i <domain>.crt
   certutil -d sql:$HOME/.pki/nssdb -L                          # list
   certutil -d sql:$HOME/.pki/nssdb -D -n "<domain> self-signed"   # remove (old cert at renewal)
   ```
   With the recommended cert, `C,,`, `CT,C,C` and `P,,` all work. `C,,` is enough; `T` and
   the 2nd/3rd fields (email, code signing) are not needed. `certutil` is in `libnss3-tools`.
5. **Extension service workers need nothing extra.** An MV3 SW `fetch()` with a matching
   host permission succeeds or fails exactly like a page load (`TypeError: Failed to fetch`
   where the page gets `ERR_CERT_*`). But there is no interstitial to click through, so a
   cert that is "click-through OK" in a tab is a hard failure for the extension.
6. **Validity:** 825 days. Chrome does not cap locally trusted certs (3650 days was accepted).
   Its 398-day limit applies only to chains to Chrome Root Store roots. 825 days is the
   limit Apple puts on all TLS server certs, so keep `-days 825`.
7. **Windows (research, not tested):** import into *Local Computer > Trusted Root
   Certification Authorities*, then restart the browser:
   `certutil -addstore -f Root <domain>.crt` (elevated). To import for the current user
   only, use `certutil -user -addstore Root <domain>.crt` or certmgr.msc > Trusted Root
   Certification Authorities > Import. Chrome's verifier on Windows reads the
   Root store at LocalMachine, CurrentUser and the Group Policy/Enterprise locations, as long
   as the cert is valid for server auth (EKU serverAuth or no EKU). Edge (112+) uses the same
   Chromium verifier and still trusts locally installed roots. Brave and other Chromium
   browsers use upstream code. Firefox has its own store (not covered).

## Alternatives considered
- **CA:FALSE + keyUsage + EKU (the "classic leaf")**: works in Chrome/Linux only with trust
  flags `P,,`; fails with `C,,`/`CT,C,C`/`CTP,C,C` (NSS reports C+P as the delegator, i.e.
  anchor only). On Windows the Root store is mapped to "anchor or leaf", so it would *probably*
  work there (untested). This is too fragile across import methods. Not recommended.
- **No basicConstraints, only SAN (+ optional EKU serverAuth)**: worked with every NSS flag.
  This is the minimal fallback. Without `CA:TRUE`, Apple's trust-settings toggle and Android
  "CA certificate" install may not treat it as a root (not tested), and with no
  name constraints, a leaked key is as bad as with any trusted root.
- **Private CA + leaf certs** was ruled out by the user's decision. It is still the
  cleaner long-term option (rotate leaf certs without touching clients).

## Evidence
Spike: Google Chrome 156.0.8078.47 (Linux, `--headless=new`), OpenSSL 3.6.3, NSS certutil
3.127 (from the `libnss3-tools` deb, extracted rather than installed). Each case used a
throwaway Chrome with `HOME` set to a temp dir, so it had a fresh NSS db at `$HOME/.pki/nssdb`
(the shared db was not touched), its own `--user-data-dir` and debugging port, and
`--host-resolver-rules="MAP <host>.<domain> 127.0.0.1"` to an `openssl s_server -www` on a
high port. An unpacked MV3 extension (host permission `https://<host>.<domain>/*`) was
loaded with CDP `Extensions.loadUnpacked` (`--enable-unsafe-extension-debugging`). The page
was tested with CDP `Page.navigate`, and the SW with `Runtime.evaluate` of `fetch()`. RSA 2048
certs, 825 days unless noted. Results (page / SW, identical in every row):

| cert (SAN `<host>.<domain>` unless noted) | no import | `P,,` | `C,,` | `CT,C,C` |
|---|---|---|---|---|
| SAN `*.<domain>, <domain>` only | AUTHORITY_INVALID | COMMON_NAME_INVALID | COMMON_NAME_INVALID | COMMON_NAME_INVALID |
| same wildcard + CA:FALSE/KU/EKU | AUTHORITY_INVALID | COMMON_NAME_INVALID | CERT_INVALID | CERT_INVALID |
| SAN only | AUTHORITY_INVALID | OK | OK | OK |
| + EKU serverAuth only | AUTHORITY_INVALID | OK | OK | OK |
| + CA:FALSE only | AUTHORITY_INVALID | OK | CERT_INVALID | CERT_INVALID |
| + CA:FALSE, KU dS/kE, EKU serverAuth (825/398/3650 d) | AUTHORITY_INVALID | OK | CERT_INVALID | CERT_INVALID (`CTP,C,C` too) |
| + CA:TRUE only | AUTHORITY_INVALID | OK | OK | OK (`CTP,C,C` too) |
| recommended (CA:TRUE pathlen:0, KU +keyCertSign, EKU, nameConstraints) | AUTHORITY_INVALID | OK | OK | OK |

- SPKI flag spike: the wildcard-only cert, served for `<host>.<domain>`,
  `--ignore-certificate-errors-spki-list=<its hash>`:
  ```
  no NSS import            page=OK  sw=OK 200
  NSS CT,C,C               page=OK  sw=OK 200
  other cert, same flag    page=net::ERR_CERT_AUTHORITY_INVALID  sw=FAIL TypeError: Failed to fetch
  headed, flag only        infobar "You are using an unsupported command-line flag: --ignore-certificate-errors-spki-list=..."
  ```
  `user-data-dir` gate: "has no effect unless --user-data-dir ... is also present".
  https://chromium.googlesource.com/chromium/src.git/+/HEAD/services/network/public/cpp/network_switches.cc ·
  https://chromium.googlesource.com/chromium/src.git/+/HEAD/services/network/ignore_errors_cert_verifier.cc ·
  bad-flags list: https://chromium.googlesource.com/chromium/src/+/main/chrome/browser/ui/startup/bad_flags_prompt.cc ·
  policies: https://raw.githubusercontent.com/chromium/chromium/main/components/policy/resources/templates/policy_definitions/Miscellaneous/CommandLineFlagSecurityWarningsEnabled.yaml ·
  https://raw.githubusercontent.com/chromium/chromium/main/components/policy/resources/templates/policy_definitions/Miscellaneous/SSLErrorOverrideAllowedForOrigins.yaml
- Name constraints: with the recommended cert trusted (`CT,C,C`), a leaf it signed for
  `<host2>.<domain>` loaded OK, and a leaf it signed for `evil.example` failed with `ERR_CERT_INVALID`.
- curl/OpenSSL with `--cacert`: the wildcard certs fail (exit 60), and every explicit-SAN cert
  passes, including CA:FALSE. Only Chrome's verifier is strict about CA:FALSE anchors.
- Chromium `trust_store_nss.cc`: `CERTDB_TRUSTED_CA` (`C`) → `ForTrustAnchor()` with
  `WithEnforceAnchorConstraints()`; `P` (terminal record + trusted) → `ForTrustedLeaf()`;
  both → anchor-or-leaf, but the comment notes that NSS reports it as delegator (anchor only).
  https://chromium.googlesource.com/chromium/src/+/main/net/cert/internal/trust_store_nss.cc
- Chromium `trust_store_win.cc`: ROOT store (LocalMachine, CurrentUser, GP, Enterprise) →
  `ForTrustAnchorOrLeaf().WithEnforceAnchorExpiry().WithEnforceAnchorConstraints()
  .WithRequireLeafSelfSigned()`, only if EKU allows server auth; TrustedPeople (LocalMachine
  only) → trusted leaf; Disallowed → distrusted.
  https://chromium.googlesource.com/chromium/src/+/main/net/cert/internal/trust_store_win.cc
- BoringSSL `verify_certificate_chain.cc`: `ApplyTrustAnchorConstraints` — "Enforce CA=true if
  basicConstraints is present"; keyUsage present ⇒ keyCertSign required.
  https://boringssl.googlesource.com/boringssl/+/main/pki/verify_certificate_chain.cc
- Chrome Root Store FAQ: locally added certs (Windows Trusted Root, macOS keychains) are honoured.
  Max-validity and CT rules apply to certs chaining to Chrome Root Store roots.
  https://chromium.googlesource.com/chromium/src/+/main/net/data/ssl/chrome_root_store/faq.md
- Edge: built-in verifier and root store since Edge 112, and locally installed roots are still trusted.
  https://learn.microsoft.com/en-us/deployedge/microsoft-edge-security-cert-verification
- Apple TLS requirements (825 days, EKU serverAuth, SAN): https://support.apple.com/en-us/103769

## Risks and open questions
- The SPKI flag is officially "unsupported", and Chrome could drop or restrict it in a
  future release. It is per launch, so a Chrome started some other way (e.g. by opening a
  link from another app while Chrome is closed) runs without it, and the extension then
  fails. Without `--user-data-dir` the flag is silently ignored. It was tested only on
  Linux Chrome 156; Windows Chrome, Edge and Brave are assumed to behave the same
  (same Chromium code).
- Windows was not tested. The CA:TRUE recommendation does not rely on the Windows
  "anchor or leaf" behaviour, so it should work. A CA:FALSE cert there is a guess.
- A `CA:TRUE` cert whose key sits on the reverse proxy can sign certs. `nameConstraints`
  limits that to `<domain>` in Chrome (tested). Very old clients may reject a critical
  nameConstraints extension. If one does, drop `critical` or the line.
- iOS/macOS and Android with the recommended cert were not tested. Apple expects
  EKU serverAuth, a SAN and ≤ 825 days, all of which the recommended cert has.
- Each new host means reissuing the cert and redistributing it to every client. If that
  becomes painful, revisit the private-CA option.
- The shared runbook's advice to add `basicConstraints = CA:FALSE` + KU without `keyCertSign`
  if clients reject the cert contradicts this spike. The reviewer should update it.
