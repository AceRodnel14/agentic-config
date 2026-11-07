# Immich media timestamps via exiftool (photos and MP4)
_Updated: 2026-11-07 · Status: adopted · Repos: chrome-extensions (media-downloader native helper)_

## Question
Which exiftool arguments make downloaded photos (JPEG/HEIC/WebP/PNG) and MP4s land at the right
instant/day in Immich, given only a UTC post time is known? How does Immich read dates and apply time zones?

## Decisions (2026-11-07)
- Adopted by the reviewer. User chose the local-offset option: OFF = the PC's UTC offset at the post time (e.g. +08:00), TS = post time converted to that offset.
- User declined a real Immich spike; the exiftool-vendored simulation stands as the evidence.

## Recommendation
Per file, with `TS` = `YYYY:MM:DD HH:MM:SS` and an explicit offset `OFF`:
```
-m -overwrite_original -api QuickTimeUTC=1
-AllDates=<TS><OFF> -CreationTime=<TS><OFF> -ModifyDate=<TS><OFF>
-OffsetTime*=<OFF>
-TrackCreateDate=<TS><OFF> -TrackModifyDate=<TS><OFF> -MediaCreateDate=<TS><OFF> -MediaModifyDate=<TS><OFF>
-FileModifyDate=<TS><OFF>
```
(`-AllDates` already sets DateTimeOriginal/CreateDate/ModifyDate; `-DateTimeOriginal=` is redundant. Track/Media tags
and OffsetTime only apply to the matching formats; with `-m` the rest is ignored silently.)
Choose OFF (user decision):
- **`+00:00` with TS = UTC time** (deterministic, machine independent): Immich shows 08:00 "UTC".
  Day grouping uses the UTC day; a post at 20:00Z (04:00 next day in UTC+8) lands on the earlier day.
- **local offset (e.g. `+08:00`) with TS = post time converted to that offset** (e.g. 16:00+08:00): same instant,
  Immich shows the user's wall clock and groups by the local day. Needs the helper to know the offset
  (Python: `datetime.fromtimestamp(t).astimezone()` = the PC's zone). Instant is identical in both.
Either is correct; zoneless (current) is not wrong in Immich either (see below) but is fragile.

## Alternatives considered
- Keep current args (zoneless): works in Immich for this server version (zoneless = UTC) but exiftool itself
  appends the PC offset to the QuickTime-UserData tag (+08:00, wrong by 8 h for strict readers: Apple Photos,
  other tools, older Immich logic), track dates stay 0000:00:00, file mtime stays the download time. Not recommended.
- Zoneless + `-api QuickTimeUTC=1` only: fixes track/UserData ambiguity less clearly than explicit offsets.
- Immich sidecar .xmp: unnecessary; embedding is simpler and survives other tools.

## Evidence
Immich v3.3.6 (latest release 2026-11-04), `main` branch files:
- https://github.com/immich-app/immich/blob/main/server/src/services/metadata.service.ts
  - `EXIF_DATE_TAGS` order: SubSecDateTimeOriginal, SubSecCreateDate, DateTimeOriginal, CreationDate, CreateDate,
    MediaCreateDate, DateTimeCreated, GPSDateTime, DateTimeUTC, SonyDateTime2, SourceImageCreateTime. First tag that
    parses wins (`firstDateTime`). Same list for photos and videos.
  - `getDates()`: timezone = exiftool-vendored `zone`; if none and the raw string ends with `Z` or `+00:00` -> `UTC+0`.
    Zoneless date: `setZone('UTC', keepLocalTime)` i.e. treated as UTC (JS local zone not used). `localDateTime` = the
    wall clock in the chosen zone, stored as UTC (used for timeline day grouping/display).
  - If no EXIF date: fallback to earliest of fileCreatedAt, mtime, birthtime. `fileModifiedAt` = file mtime (stats.mtime).
  - A sidecar's dates override embedded ones.
- https://github.com/immich-app/immich/blob/main/server/src/repositories/metadata.repository.ts : ExifTool options
  `defaultVideosToUTC: true, backfillTimezones, inferTimezoneFromDatestamps, inferTimezoneFromTimeStamp, useMWG`.
  (exiftool-vendored: OffsetTimeOriginal feeds SubSecDateTimeOriginal's zone; QuickTime dates are UTC.)
- Immich pins exiftool-vendored ^39 (package.json); I used 39.2.0 (bundled exiftool 13.61).

Spike (scratchpad `.../scratchpad/rnd/`, `.../scratchpad/immich/vend/sim.mjs` re-implements firstDateTime+getDates with Immich's
exact ExifTool options on exiftool-vendored 39.2.0; no real Immich run). Host zone UTC+8.
- Current args on JPEG/HEIC/WebP/PNG: tag DateTimeOriginal "2026:11:05 08:00:00", zoneless -> instant 08:00Z, local 08:00. OK.
- Current args on the Reddit MP4: exiftool 13.59 writes QuickTime-UserData DateTimeOriginal `08:00:00+08:00` (PC offset), XMP-exif
  zoneless; track dates 0000. Immich's reader picked the zoneless XMP value (plain `exiftool -json` also does) -> 08:00Z. So no
  8 h error in Immich today, but the +08:00 tag is a latent wrong value (a reader preferring UserData would give 00:00Z).
- Recommended args, OFF=+00:00, TS=08:00:00: photos pick SubSecDateTimeOriginal `08:00:00+00:00` -> instant 08:00Z, tz UTC;
  MP4 DateTimeOriginal `+00:00` in UserData and XMP; QuickTime/Track/Media dates all 08:00:00 (stored UTC); FileModifyDate
  shows `16:00:00+08:00` on the UTC+8 host = 08:00Z (set correctly even in the same run as -overwrite_original).
- OFF=+08:00, TS=16:00:00: photos `16:00:00+08:00`, zone UTC+8, instant 08:00Z, localDateTime 16:00; MP4 same, with QuickTime/Track/Media
  dates still 08:00:00 (QuickTimeUTC converts to UTC). OffsetTime/OffsetTimeOriginal/OffsetTimeDigitized written as the offset.
- PNG gets ExifIFD + PNG CreationTime; the EXIF OffsetTime is written, so Immich reads it the same as JPEG.
- Real Immich: docker is available on this host, but a spike needs server + postgres (vectorchord) + redis images
  (several GB, ~20-30 min incl. pulls and a library scan). Not run (the user declined). The simulation uses the same library
  and logic, so residual risk is only UI display/rendering, not parsing.

## Risks and open questions
- Not verified against a running Immich (UI label/day grouping); only parsing logic replicated.
- Immich may change the tag list/timezone logic; re-check on major upgrades.
- Re-sending already processed files is safe (idempotent). `-FileModifyDate` needs write access; failure is reported by exiftool.
- exiftool `-api QuickTimeUTC=1` is required for correct MP4 mvhd/track UTC values when the PC is not UTC.
- Local-offset choice depends on the PC zone (DST regions would use the offset at that date; Python astimezone() on the timestamp handles it).
- exiftool resets options at each `-execute`: in a multi-file argument file, repeat `-api QuickTimeUTC=1` in every
  block (on the command line it only reached the first file).
