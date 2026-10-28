# Internal domain TLS: renewing the wildcard cert

`<domain>` is the user's internal domain, served by their own DNS. Every homelab service
lives under it (`<host>.<domain>`), in Kubernetes and outside it (VMs, LXC, compose hosts).
In Kubernetes, Traefik serves apps over HTTPS (`websecure`, preferred) with the TLS secret
`homelab-tls`. The cert is a self-signed wildcard for `*.<domain>` and `<domain>`.

Renew with about 30 days left; keep a calendar reminder. Agents never read or store the key.

## The cert
`<domain>.cnf` on `<cert-host>`:
```ini
[ req ]
default_bits       = 4096
prompt             = no
default_md         = sha256
distinguished_name = dn
x509_extensions    = v3_req

[ dn ]
C  = XX
ST = <state>
L  = <city>
O  = <org>
OU = <org-unit>
CN = *.<domain>

[ v3_req ]
subjectAltName = @alt_names

[ alt_names ]
DNS.1 = *.<domain>
DNS.2 = <domain>
```
- `*.<domain>` covers one label only: `a.<domain>` yes, `a.b.<domain>` no. `DNS.2` covers the bare domain.
- `-days 825` is the longest Apple devices accept; don't go higher.
- If Apple or Chrome clients reject the cert, add these to `[ v3_req ]`:
  `extendedKeyUsage = serverAuth`, `keyUsage = digitalSignature, keyEncipherment`, `basicConstraints = CA:FALSE`.

## 1. Check expiry
```bash
openssl x509 -in <domain>.crt -noout -enddate -ext subjectAltName
openssl s_client -connect <host>.<domain>:443 -servername <host>.<domain> </dev/null 2>/dev/null | openssl x509 -noout -enddate -ext subjectAltName
```

## 2. Regenerate on `<cert-host>`
Backs up the old pair, makes the new one, checks SANs and that key and cert match
(the two hashes must be equal).
```bash
cp <domain>.crt <domain>.crt.$(date +%F).bak
cp <domain>.key <domain>.key.$(date +%F).bak
openssl req -x509 -nodes -days 825 -newkey rsa:4096 -keyout <domain>.key -out <domain>.crt -config <domain>.cnf
chmod 600 <domain>.key <domain>.key.*.bak
openssl x509 -in <domain>.crt -noout -subject -enddate -ext subjectAltName
openssl x509 -noout -pubkey -in <domain>.crt | sha256sum
openssl pkey -pubout -in <domain>.key | sha256sum
```

## 3. Kubernetes: replace `homelab-tls` (the user runs this)
The secret exists in each namespace that uses it. Traefik watches it and needs no
restart; a workload that mounts the secret itself needs `kubectl rollout restart`.
```bash
kubectl get secret -A --field-selector metadata.name=homelab-tls
for ns in $(kubectl get secret -A --field-selector metadata.name=homelab-tls -o jsonpath='{.items[*].metadata.namespace}'); do kubectl create secret tls homelab-tls -n "$ns" --cert=<domain>.crt --key=<domain>.key --dry-run=client -o yaml | kubectl apply -f -; done
openssl s_client -connect <host>.<domain>:443 -servername <host>.<domain> </dev/null 2>/dev/null | openssl x509 -noout -enddate
```

## 4. Hosts outside Kubernetes
On each host that serves `<host>.<domain>` itself, replace the cert and key where the
service or its proxy reads them, then reload or restart it, and check with the
`s_client` command above.

## 5. Clients
Self-signed means every device that trusted the old cert needs the new `.crt` (never the
key). On iOS: install the profile, then turn on full trust in Settings > General > About >
Certificate Trust Settings.

## 6. Stored copy
Update the GitLab-only `ssl/` copy in the kubernetes-manifests repo through its own MR (the
user does this). That repo is mirrored to GitHub: the key must stay out of the mirror
(ignored path or `.substitute` mapping).
