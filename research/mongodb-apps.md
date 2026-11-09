# MongoDB in apps (Go + official driver v2, compose, data compatibility)
_Updated: 2026-11-08 · Status: adopted (with reviewer edits) · Repos: a Node/mongoose watch-list app being rewritten to the Go app template; external existing MongoDB, case-insensitive unique titles chosen_

## Question
How should a small Go app (template: stdlib HTTP, `internal/store` interface,
distroless, `/healthz` + `/readyz`) use MongoDB: driver, server image in compose, Mongo as the single required store,
reading an existing mongoose-created database in place, and what belongs in the standards.

## Recommendation
1. Driver: `go.mongodb.org/mongo-driver/v2` (spiked with v2.10.0, Go 1.26). v1 is deprecated since 1.17.8.
2. Store: Mongo is the single, required store (no json/other backend, no `STORAGE` switch). Keep a small
   `internal/store` package with a `Store` interface only if it helps unit tests (fake in memory); `MONGO_URI` (full URI,
   may hold credentials, never committed; `.env.example` carries a placeholder only).
3. Startup: the app starts without Mongo; `/readyz` is 503 until Mongo responds.
4. Connection: `mongo.Connect(opts)` (v2 takes no ctx and does not block), then ping in a background goroutine with retry;
   `/healthz` always 200; `/readyz` pings with a short ctx (2s) and returns 503 on error. Do NOT exit when Mongo is down
   (mongoose app did `process.exit(1)`), consistent with apps.md.
5. IDs: `bson.ObjectID` in the store, hex string in the API (`ObjectIDFromHex` error -> 400/404). Keeps existing `_id`s valid.
6. Indexes: `EnsureIndexes` at first successful connect (idempotent, in the background goroutine, not at startup).
   Keep the existing `title_1` unique index. Case-insensitive uniqueness is an optional extra index
   (`title_ci`, collation `{locale:"en", strength:2}`); see risks.
7. Test: Mongo-backed tests run only with `TEST_MONGO_URI` (skip otherwise), mirroring `TEST_DATABASE_URL`; use a random
   throwaway database name per run and drop it at the end. Testcontainers adds a heavy dependency plus Docker-in-CI
   needs; not worth it here.
8. Compose: the default is the app alone with an external `MONGO_URI` (no bundled server). A bundled server is optional and asked
   of the user first (`docker-compose.db.yml` with `mongo:8.0-noble`, minor pinned per containers.md; currently 8.0.34). When
   bundled: `${MONGO_INITDB_ROOT_PASSWORD:?set MONGO_INITDB_ROOT_PASSWORD}`, named volume on `/data/db`, no published port,
   healthcheck `mongosh --quiet --eval 'db.adminCommand("ping").ok' | grep -q 1` left commented (containers.md).

## Alternatives considered
- **Mongo server tag**: 8.0 (major, EOL Oct 2029) is the conservative pin. 8.3 is a rapid release (supported to Oct 2029 per the
  lifecycle table, but rapid-release churn); 9.0.4 is `latest` on Ubuntu `resolute` (new major, too fresh for a hobby store);
  7.0 (jammy) EOL Aug 2027. Choose 8.0-noble, bump minor deliberately. Ask what server version runs today (the driver supports server 4.4+ going forward, 4.2 deprecated in driver 2.6).
- **Testcontainers-go**: works, but pulls a large dep tree and needs a Docker socket; env-gated skip is the template precedent.
- **mongoose-style ODM (mgm etc.)**: unnecessary for one collection; use the raw driver with a typed struct.
- **FerretDB / Postgres-backed Mongo API**: rejected, user wants real MongoDB.

## Evidence
Sources (fetched 2026-11-08):
- Go driver release notes (2.5 .. 2.9.3, deprecations, 4.2 server deprecated, 2.9 breaking changes): https://www.mongodb.com/docs/drivers/go/current/reference/release-notes/
- Driver module / upgrade guide: https://pkg.go.dev/go.mongodb.org/mongo-driver/v2 , https://www.mongodb.com/docs/drivers/go/current/reference/upgrade/
- Docker official image docs (env vars, `/data/db`, tags, archs amd64+arm64v8): https://hub.docker.com/_/mongo , https://github.com/docker-library/docs/tree/master/mongo
  Tags seen: 9.0.4 resolute, 8.3.13 noble, 8.0.34 noble, 7.0.45 jammy.
  `MONGO_INITDB_ROOT_USERNAME/PASSWORD` both required; creates a root user in `admin` and enables auth; ignored when `/data/db`
  already holds a database; `_FILE` variants only for these two; init scripts run from `/docker-entrypoint-initdb.d`.
- Production notes (AVX on x86_64 for 5.0+; ARMv8.2-A on arm64 for 5.0+; Raspberry Pi 4 unsupported; kernel 6.19-7.0.13 incompatibility, fixed in 7.0.14): https://www.mongodb.com/docs/manual/administration/production-notes/
- Pi 5 crash report on `mongo` 8.0.5+ (exit 139, kernel in the affected range; closed as duplicate; workaround 8.0.4 or newer kernel): https://jira.mongodb.org/browse/SERVER-129295
- Lifecycle: https://www.mongodb.com/legal/support-policy/lifecycles (7.0 EOL 2027-08-31, 8.0 EOL 2029-10-31).

Spike (amd64, Docker 29.9.1, Go 1.26.7, `mongo:8.0-noble` = server 8.0.34, driver v2.10.0), throwaway under the scratchpad:
```
connect err: <nil>            # mongo.Connect(opts) does not block
ping err: <nil>               # retry loop with Ping(ctx, readpref.Primary())
idx1 title_1 <nil>            # unique index on existing-style doc
idx2 ci (same keys, other name) title_ci <nil>   # a 2nd unique index, same keys, collation strength 2: allowed
dup ci insert IsDup: true     # "old one" rejected vs "Old One"
dup exact IsDup: true         # mongo.IsDuplicateKeyError maps to 409
decoded {ID:ObjectID(..) Title:Old One ... CreatedAt/UpdatedAt time.Time V:0}
bad id: the provided hex string is not a valid ObjectID
notfound: true                # errors.Is(err, mongo.ErrNoDocuments)
down ping: true 1.5s          # ServerSelectionTimeout bounds a ping to a dead host
ci find count 1               # per-query Collation needed to match case-insensitively on a non-collated query
```
Healthcheck: `mongosh --quiet --eval 'db.adminCommand("ping").ok'` inside the container answers `1` without credentials
(ping needs no auth), so no password on the command line.

### Driver usage notes (v2)
- Import path `.../mongo-driver/v2/{mongo,mongo/options,bson,mongo/readpref}`; `bson.ObjectID` (not `primitive.ObjectID`);
  `mongo.Connect(opts)` has no ctx argument.
- Options: `options.Client().ApplyURI(uri).SetServerSelectionTimeout(5s).SetConnectTimeout(5s)`; pass a per-call
  `context.WithTimeout(r.Context(), 5s)` on every operation. Without `ServerSelectionTimeout` the default is 30s.
- `defer client.Disconnect(ctx)` in graceful shutdown. Do not log the URI (contains credentials).
- URI for an app user created in the `admin` database must carry `?authSource=admin`; the database name is in the path.
- Unique violation: `mongo.IsDuplicateKeyError(err)`; bulk insert with `SetOrdered(false)` returns a `BulkWriteException`
  whose write errors with code 11000 are the duplicates (CSV import: count them, report `imported`/`skipped` rather than
  silently saying success like the old app did).
- Struct tags: `bson:"_id,omitempty"`, `bson:"createdAt"`, `json:"id"`.

## Migration / in-place compatibility (mongoose 8 `Watch` model)
- Collection: mongoose pluralizes+lowercases `Watch` to `watches`. Database name comes from the URI path.
- Document: `{_id: ObjectId, title: string, link?, location?, image?: string, watched: bool, createdAt: Date, updatedAt: Date, __v: int}`.
  `createdAt/updatedAt` are BSON dates (map to `time.Time`); `__v` is mongoose's version key, ignore on read (`bson:"__v,omitempty"`
  or don't map it; the driver drops unknown fields on decode) and don't write it. Optional fields may be absent: use `omitempty`
  carefully, since `watched` was defaulted so it is always present, but link/location/image may be missing or empty.
- Index: mongoose autoIndex created unique `title_1` on `title`. The Go app should create the same (`title_1`, unique) so
  `CreateOne` is a no-op; a different name or options for the same keys causes an IndexOptionsConflict (code 85/86).
- Writes from the Go app: set `createdAt`/`updatedAt` itself (`time.Now().UTC()`), update `updatedAt` on toggle/edit
  (mongoose did it implicitly). Keep `_id` as ObjectID so old data and any export/import keep working. Old and new app can
  even run against the same DB during cutover.
- The old CSV format (`title,link,location,image,watched`, `watched` is the literal `true`) should stay accepted.
- Cutover: back up first (`mongodump` of the one DB), stop old pod, start new one. No data transform required.

## Risks and open questions
- **ARM/Pi**: Mongo 5+ needs AVX (x86_64) or ARMv8.2-A (arm64). Pi 4 and older: not supported. Pi 5 is ARMv8.2-A, but
  Linux kernels 6.19-7.0.13 crash Mongo (detected, mongod stops/segfaults, SERVER-129295; fixed in kernel 7.0.14+); the
  workaround reported on the ticket is `mongo:8.0.4`, which is not a good long-term pin. Compose db file must document this;
  such hosts must use a remote Mongo. VMs without AVX passthrough (some hypervisor CPU models) also fail.
- Case-insensitive unique index (chosen by the user for the watch-list app): a new `title_ci` index fails to build if existing titles collide case-insensitively
  (`foo` and `Foo`); check first (`aggregate` on `$toLower`). It also changes behaviour (user decision). Cheaper alternative:
  keep `title_1`, normalise on the app side only for display. Default recommendation: keep exact-match uniqueness unless asked.
- Search/filter features: a plain `$regex` with `regexp.QuoteMeta` (escaped, anchored not required) is fine for hundreds of
  rows; a text index is overkill. Edit entry = `$set` of fields plus `updatedAt`; both work on either backend.
- The driver now has release cadence around monthly with CVE-fix patches (2.8.2, 2.9.1, 2.9.2); renovate/dependabot plus
  `govulncheck` are advisable. 2.9 listed breaking changes (see upgrade guide); pin by `go.mod` and bump deliberately.
- Auth model: root via `MONGO_INITDB_ROOT_*` is fine for a private compose stack; for a shared Mongo create a per-app user with
  `readWrite` on one DB (readWrite includes createIndex) via an init script; do not run the app as root.
- Only amd64 was spiked; arm64 images exist (`arm64v8`) per the official image page but were not run.
- Not checked: Mongo replica sets/transactions (not needed), TLS to Mongo (add `tls=true` in URI if the server needs it).

## Proposed standards section (apps.md or a new databases.md)
### MongoDB in apps
- Postgres stays the default (apps.md); use Mongo only when the user asks or the app already uses it. A Mongo app has Mongo as
  its single required store (no storage switch).
- Go: `go.mongodb.org/mongo-driver/v2` (never v1, never an ODM). `mongo.Connect` then background ping/retry; the app starts
  and serves `/healthz` while Mongo is down; `/readyz` pings with a 2s timeout and returns 503 on failure. Never `os.Exit` on a
  missing DB.
- Set `ServerSelectionTimeout` and `ConnectTimeout` (about 5s) and a context timeout on every operation; disconnect on SIGTERM.
- Config is one `MONGO_URI` env var (credentials inside, `authSource` set when the user lives in `admin`); never commit it, never log
  it; `.env.example` holds a placeholder.
- Create indexes idempotently from code (`Indexes().CreateOne`), with the same name/options as any existing index; map
  `mongo.IsDuplicateKeyError` to 409; use `bson.ObjectID` internally, hex strings in the API; set `createdAt/updatedAt` in code.
- Existing databases are read in place: keep collection, field names and `_id` types; do not rename without a migration note.
- Tests that need Mongo run only when `TEST_MONGO_URI` is set (skip otherwise), against a random throwaway database that is dropped
  afterwards.
- Compose: when the user already runs MongoDB, the default is the app alone with `MONGO_URI` (no bundled server). A bundled
  server is optional and asked first (core.md Keep it simple). When bundled: `mongo:<major>.<minor>-<ubuntu-suite>` (e.g.
  `mongo:8.0-noble`), `MONGO_INITDB_ROOT_PASSWORD: ${MONGO_INITDB_ROOT_PASSWORD:?...}`, named volume on `/data/db`, no published
  port, healthcheck (`mongosh --quiet --eval 'db.adminCommand("ping").ok'`) left commented (containers.md). CI's compose check
  supplies only a dummy `POSTGRES_PASSWORD`, so a guarded Mongo password belongs in a file CI does not check, or needs a
  gitlab-actions change.
- Empty/unset `MONGO_URI`: the app still starts, logs once that it is unset, `/healthz` 200, `/readyz` 503, `/api` 503 (CI smoke
  run with `.env.example` defaults).
- The database name comes from the URI path; mongoose used `test` when the path was empty, so an app reading mongoose data in
  place defaults to `test`. Log the db name, never the URI.
- A wanted extra unique index (e.g. case-insensitive collation) is created idempotently in the background. If the build fails
  because values collide, log an ERROR naming the colliding values and the fix, keep serving with the old index, `/readyz`
  unaffected. Never drop an existing index from code without the user's yes.
- Toggle-style updates are one atomic `FindOneAndUpdate` (pipeline update with `$set` and `$not`), not read-modify-write.
- Hardware: Mongo 5+ needs AVX (x86_64) or ARMv8.2-A (arm64): not Raspberry Pi 4 or older; Linux kernels 6.19-7.0.13 crash it.
  Check before choosing Mongo for a Pi host.
