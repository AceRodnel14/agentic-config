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
- [immich-media-timestamps-exiftool.md](immich-media-timestamps-exiftool.md) (adopted): exiftool args so photos and MP4s land at the right instant and day in Immich (local offset + OffsetTime*, QuickTimeUTC per -execute block, track/media dates, FileModifyDate).
