# Pure-Go ICMP echo (ping) in a distroless nonroot image
_Updated: 2026-11-09 · Status: adopted · Repos: subnet-scanner_

## Question
Best way to do ICMP echo from Go (CGO_ENABLED=0, amd64+arm64) inside
`gcr.io/distroless/static-debian12:nonroot` (no ping binary, uid/gid 65532), replacing
`ping -c 3 -W 1 <ip>` x 50 parallel (alive if any of 3 probes answers).

## Recommendation
`golang.org/x/net/icmp` v0.62.0 with unprivileged `udp4` ping sockets, one socket per host,
3 probes with a 1 s read deadline each. Needs only the sysctl `net.ipv4.ping_group_range`
to include GID 65532. No capabilities, can keep `cap_drop: [ALL]`, read-only rootfs and
`no-new-privileges`. x/net is already the stdlib-adjacent, Go-team module (BSD-3), one
indirect dep (x/sys v0.49.0).
- Docker / compose: nothing needed on current Docker (default range is `0 2147483647`, observed on
  Docker 29.9.1). Make it explicit and robust anyway:
  `sysctls: { net.ipv4.ping_group_range: "0 2147483647" }` (or `"65532 65532"`).
- Kubernetes: `net.ipv4.ping_group_range` is a SAFE sysctl since 1.18, so no kubelet flag:
  `spec.template.spec.securityContext.sysctls: [{name: net.ipv4.ping_group_range, value: "0 2147483647"}]`
  (value `"65532 65532"` also works; set explicitly because containerd/CRI-O default is
  often `1 0` = disabled). Not allowed with `hostNetwork: true` (net.* sysctls). Keep
  `runAsNonRoot`, `runAsUser/Group 65532`, `capabilities.drop: [ALL]`, `readOnlyRootFilesystem`.
  Scanning from a pod only sees the pod network/CNI reachability, not the node LAN; ICMP to
  LAN ranges needs the pod to be able to route there (egress NetworkPolicy must allow ICMP).
- Testability seam: `type Pinger interface { Ping(ctx context.Context, ip netip.Addr) (bool, error) }`;
  scanner takes a Pinger (worker pool of 50 via semaphore) and tests use a fake. Keep the real
  one thin (`icmpPinger`), integration-tested against 127.0.0.1 only when ping sockets are
  permitted (`t.Skip` on `socket: permission denied`). Also expose the sysctl error: on
  `permission denied` from `ListenPacket`, log a clear hint naming the sysctl (the failure
  looks like "host dead" otherwise: treat a listen error as a scan error, not "dead").

## Alternatives considered
1. Raw `ip4:icmp` + NET_RAW for non-root: does NOT work in distroless nonroot. Spike: nonroot +
   `--cap-add NET_RAW` still fails with `operation not permitted`, because Docker puts caps in
   the bounding/permitted set but not effective/ambient for a non-root uid. Fixes: file caps
   (`setcap cap_net_raw+ep` needs a setcap tool, xattr in layers, breaks on nosuid / no-new-privileges,
   awkward in distroless/multi-stage), or Kubernetes ambient caps (not supported by k8s,
   KEP stalled) , or run as root (violates standard). Also raw sockets receive every ICMP reply on
   the host, so ID/seq/source matching is mandatory with 50 parallel pings. Reject.
2. `github.com/prometheus-community/pro-bing` v0.9.1 (MIT, Prometheus community, go 1.25, deps
   x/net, x/sync, google/uuid). Works with the same udp4 sockets (default unprivileged mode, same
   sysctl requirement; README documents the sysctl or `SetPrivileged(true)` + setcap). Handles
   ID/seq, count, timeout, and stats. Valid choice but adds 3 deps and a Pinger-per-host with
   goroutine and callbacks for what is ~40 lines on x/net; its interface is concrete, so the seam
   is still ours. Pick it only if RTT/loss stats or IPv6 are wanted later.
3. Shelling out to `ping` (alpine + iputils/busybox with cap): rejected by the user; needs
   alpine image and NET_RAW/setcap.

## Evidence
- Versions (proxy.golang.org, 2026-11-09): golang.org/x/net v0.62.0 (2026-10-27, go 1.26.0),
  golang.org/x/sys v0.49.0, pro-bing v0.9.1 (2026-06-29).
- Spike (scratchpad, Go 1.26.7, Docker 29.9.1 on WSL2; static amd64 binary + arm64 cross-built
  OK (arm64 was cross-compiled only, not run), in distroless static-debian12:nonroot; 50 goroutines, 127.0.0.1..50, 3 tries x 1 s):
  - default sysctl: `udp4 50 map[alive:50]`
  - `--sysctl net.ipv4.ping_group_range="65532 65532"`: 50 alive
  - `"1 0"` or `"0 100"`: `ERR socket: permission denied`
  - raw nonroot: `operation not permitted`; raw nonroot + `--cap-add NET_RAW`: still `operation not permitted`;
    raw as root: alive
  - dead hosts (TEST-NET): `dead`, ~3 s worst case per dead host (3 probes x 1 s)
  - `--cap-drop ALL --read-only --security-opt no-new-privileges` with udp4: alive/dead correct.
- Matching pitfalls: for udp4 ping sockets the kernel assigns the ICMP ID per socket, overwrites the
  ID you put in the packet, and delivers only replies for that socket, so with one socket per host
  there is no demux code; replies from a different host cannot arrive. Compare nothing but the
  type (EchoReply) and, optionally, seq. Do NOT share one socket across hosts (the same kernel ID
  for all; you would have to match by peer address). Raw sockets: match peer IP + ID + seq yourself
  (the spike does) and use a per-process-unique ID.
- Timeouts: write probe, `SetReadDeadline(now+1s)`, loop reading until deadline (ignore non-reply
  messages), return alive on first reply, else next seq; max ~3 s per dead host. Use
  `context` cancellation by closing the conn. Open at most 50 sockets at once (fd limits fine).
- Other quirks: `ParseMessage(1, b)` (protocol 1 = ICMPv4) and for udp4 the received payload has no
  IP header; destination must be `*net.UDPAddr`. Destination-unreachable errors may surface as
  read errors on udp4 sockets; treat them as dead. Broadcast/.0/.255 addresses may need skipping.
- Sources: https://pkg.go.dev/golang.org/x/net/icmp ,
  https://kubernetes.io/docs/tasks/administer-cluster/sysctl-cluster/ (safe set, ping_group_range since 1.18),
  https://github.com/prometheus-community/pro-bing (README sysctl/setcap section, go.mod v0.9.1),
  https://man7.org/linux/man-pages/man7/icmp.7.html (ping_group_range),
  https://proxy.golang.org/golang.org/x/net/@latest.

## Risks and open questions
- Hosts with ping_group_range disabled (kernel default `1 0`) and runtimes not setting it
  (containerd, CRI-O): the pod sysctl is mandatory there. Docker's default was observed, not
  source-verified here (believed added in Docker 20.10.x).
- Ping sockets require Linux kernel >= 3.0 and net namespace support; fine on WSL2/Docker Desktop.
- Docker Desktop on macOS/Windows: containers sit behind a VM NAT, so scanning the real LAN
  yields wrong results (host networking differs); real use is Linux hosts or k8s pods.
- `network_mode: host` in compose with sysctls: net.* sysctls are rejected; set the host sysctl instead.
- Would change the recommendation: IPv6 / RTT stats needed (then pro-bing); an environment where
  the sysctl cannot be set (then root + NET_RAW is the only route, a standards exception).

## Proposed standard (containers.md / go.md, reviewer decides)
"ICMP from Go: use golang.org/x/net/icmp with `udp4` ping sockets (one socket per host), never raw
sockets or a `ping` binary. Set `net.ipv4.ping_group_range` explicitly: compose `sysctls`, k8s
`securityContext.sysctls` (safe sysctl since 1.18). Keep non-root and `drop: [ALL]`; no NET_RAW."
