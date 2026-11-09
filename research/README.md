# Research notes

One file per topic: `<topic-slug>.md`, written by the `platform-std:rnd` agent when it
researches something the standards and repos don't cover yet. The orchestrator and the
reviewer check here before sending a topic to rnd, and rnd builds on an existing note
instead of starting over.

Each note has a status: `proposed` (rnd's recommendation), `adopted` (the reviewer
accepted it; often it also becomes a `standards/*.md` section) or `rejected`.

Generic knowledge only. Review notes before committing: they must never contain
secrets, tokens, passwords, usernames, IPs, real account IDs or the user's own domains
and hostnames (public or private), and project-specific
findings belong in `context/<repo>.md` instead.

## Index

- [docker-minor-pinning.md](docker-minor-pinning.md) (adopted): pin Docker base images and apk packages to at least the minor version; distroless keeps the rolling tag.
- [rednote-media-downloader.md](rednote-media-downloader.md) (adopted): add rednote.com to an MV3 extension without request signing: post data from the /explore SSR state (one fetch per click), originals from ci.xiaohongshu.com probed with a ranged GET, redId from the profile DOM; captcha after bursts of fetches.
- [naver-blog-media-downloader.md](naver-blog-media-downloader.md) (adopted): add Naver Blog photos to an MV3 extension from the loaded DOM only: data-linkdata src rewritten to postfiles.pstatic.net ?type=w3840, publish time from postWriteDate / addDate (KST text fallback), desktop iframe via all_frames, no Referer or host permission needed.
- [naver-entertain-media-downloader.md](naver-entertain-media-downloader.md) (adopted): Naver Entertain news photos from the loaded page only: original file by stripping the imgnews query, press name from the Next.js RSC officeInfo.hname (logo alt fallback), publish time from serviceDatetime (KST, 입력 text fallback), fotorama viewer slide-change race handled by re-reading until footer and picture agree.
- [go-icmp-ping-distroless.md](go-icmp-ping-distroless.md) (adopted): pure-Go ICMP ping in distroless nonroot: x/net/icmp udp4 ping sockets, explicit ping_group_range sysctl, no NET_RAW. The proposed standards text is not yet in go.md/containers.md.
- [mongodb-apps.md](mongodb-apps.md) (adopted): MongoDB in Go apps (driver v2, server 4.4+, external `MONGO_URI` by default, background connect, in-place use of mongoose data, case-insensitive unique index).
>>>>>>> research/README.md
