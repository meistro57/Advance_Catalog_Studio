# Verification log — Advance Steel 2026

Manual evidence for anything the repo treats as **verified**. Every write path
in `TODO.md` is gated on an entry here. Add a new section per test; never edit a
past entry except to correct it (note the correction).

Each entry records:

- Advance Steel build / service pack, and where it ran (test VM, never a live
  project database);
- the catalog or style file used (name, source, checksum if practical);
- the exact operation (tool page, wizard, SQL script) and the expected result;
- the observed result, with a log line, screenshot path, or import message;
- verdict: **pass**, **fail**, or **inconclusive**, plus what that unblocks.

## Template

```
### A0 — <short title>

- Date / operator:
- AS build:
- File(s):
- Operation:
- Expected:
- Observed:
- Evidence: <path to screenshot/log inside the repo, if publishable>
- Verdict: pass | fail | inconclusive
- Unblocks: <TODO item(s)>
```

## Pending

| ID | Item | Status |
| --- | --- | --- |
| A1 | Bolt `Position1..6` semantics | not started |
| A2 | Anchor `Position` semantics | not started |
| A3 | Shear-stud clone round trip and `ConnectorRelations.Key` | **pass** across metric (`Nelson H4L`) and imperial (`Nelson H4L-Inch`) AS 2026 exports + SQL Server 2019 round trip (A3.1) |
| A4 | Drawing-style edit round trip (same-name import) | not started |
| A5 | `AstorDetailsBase` enum labels in the AS UI | **pass** for dimension point selection, direction, and strategy types via `AstorDetails.mdf` (A5.2) |
| A6 | Exported `.mdf` / `.ldf` pair imports cleanly | **blocked** on live Advance Steel 2026 import; automated SQL Server 2019 export/detach round trip passed (A6.11); checklist in `docs/a6-manual-verification.md` |
| A7 | DXF hand-edit diff against a real before/after pair | not started; parser and diff are covered by synthetic fixtures only |

## Known results

### A3.1 — Shear-stud schema, `ConnectorRelations.Key`, `SetBolts.Type`, and SQL Server 2019 clone round trip

- Date / operator: 2026-11-10 / Mark Hubrich (`raw_files/Nelson H4L.mdf` metric
  export and `NELSON_STUDS` / `Nelson H4L-Inch` imperial export from Advance
  Steel 2026).
- AS build: Advance Steel 2026 (file version 904).
- File(s): `raw_files/Nelson H4L.mdf` (`sha256: a918c6a3...`, 31 studs across
  6 / 10 / 13 / 16 mm) and `NELSON_STUDS.mdf` (`sha256: bd9bf787...`, 75 studs
  across 1/4" `6.35 mm`, 3/8" `9.525 mm`, 1/2" `12.7 mm`, 5/8" `15.875 mm`).
- Operation: inspected DDL, primary/unique constraints, `COLUMNPROPERTY(..., 'IsIdentity')`,
  and row contents across both exports in the SQL Server 2019 scratch container,
  then created a fresh shear-stud catalog from `CATALOG_TEMPLATES['shear stud']`,
  applied a multi-table diameter clone (`16.0 -> 19.0 mm`, lengths `40, 50, 60 mm`)
  via `shear_studs.apply_clone()`, verified `get_browser_model()` and
  `health.build_report()`, and detached at file version 904.
- Observed:
  - **7-table schema identical across both exports:** `ConnectorStandard` (PK `Key`
    `NVARCHAR(64)`), `ConnectorMaterial` (PK `Key` `NVARCHAR(64)`),
    `ConnectorDiameters` (PK `Key` `FLOAT`), `ConnectorDistances` (composite PK
    `Key, HoleTolerance`), `ConnectorRelations` (PK `Key` `INT NOT NULL`,
    `IsIdentity = 0`), `SetBolts` (composite PK `Standard, Material, Diameter, Length`),
    and `Sources` (PK `Short` `NVARCHAR(15)`).
  - **`ConnectorRelations.Key` allocation:** Non-identity `INT NOT NULL` in both
    exports. In `Nelson H4L` (metric), keys are `1, 2, 3, 4`; in `Nelson H4L-Inch`
    (imperial), keys are `5, 6, 7, 8`, confirming sequential `max(Key) + 1`
    allocation across connector standards in `AstorBase.mdf`.
  - **`SetBolts.Type`:** `2` on all 31 rows of `Nelson H4L` and all 75 rows of
    `Nelson H4L-Inch` (106 / 106 stud records), vs `1` in bolt catalogs.
  - **Imperial naming conventions in `Nelson H4L-Inch`:** `ConnectorDiameters.RunName`
    uses `'   1/4 inch'`, `'   3/8 inch'`, `'   1/2 inch'`, `'   5/8 inch'`;
    `SetBolts.Name` strips `-Inch` from `Standard` and formats reduced inch
    fractions (`'Nelson H4L 1/4 x 3/8'`, `'Nelson H4L 1/4 x 1 1/8'`). Also caught
    6 IEEE-754 near-duplicate length pairs on `12.7 mm` (`38.099999999999994` vs
    `38.1`, etc.) authored in Autodesk's delivered `Nelson H4L-Inch` table.
- Verdict: **pass**.
- Unblocks: **Issue #4 (`TODO` D1, D2, D5)** — transactional clone apply
  (`/db/<db>/shear-stud-browser/clone-apply`), new-catalog scaffolding
  (`CATALOG_TEMPLATES['shear stud']`), imperial `RunName` / `Name` support, and
  the pre-export checklist.

### A5.1 — Dimension direction and type from a real railing detail

- Date / operator: 2026-11-03 / Mark Hubrich (drawing and export); export read
  at SQL level in the scratch container.
- AS build: Advance Steel 2026 (build not recorded).
- File(s): `Marks 6 - Railing (Mp is Handrail)` style export (`.mdf`/`.ldf`,
  not committed) and the detail it produced (front view, `MA1`, Pipe 1 1/4 Std,
  1 1/2" = 1'-0").
- Operation: compared each `DetViewDimRequestLinear` of the front view's
  strategy (`RAIL FRONT MINIMAL`, items 1-3, all `Type` 2) with the dimensions
  printed on the detail.
- Expected: one printed chain per request that finds points.
- Observed:
  - `X view - Railing Posts` (Direction 0, ArrangeAbove 0; points: post
    system lines "Bottom-Any" + `Assembly overall`) printed the bottom string
    8 13/16" · 3'-11" ×5 · 13/16", horizontal, below the view.
  - `X - Extremes - Top` (Direction **4**, ArrangeAbove 1; point
    `Mp | Extreme`) printed 19'-3 9/16" **parallel to the sloped handrail**
    (the main part), above the view.
  - `Y - Assembly overall - Top` (Direction **5**, ArrangeAbove 1; point
    `Assembly overall`) printed nothing visible.
  - Every printed chain shows segment values, not running totals
    (`DetViewDimStrategyItems.Type` = 2).
- Evidence: Mark's screenshot of the detail (not committed).
- Verdict: **inconclusive**. One drawing is consistent with Direction 4 =
  "along the main part's X axis" and Type 2 = a relative (chained) linear
  dimension, but neither number has been read from the DSM's own lists.
  The editor shows both as **observed**, never as verified. Direction 5 is
  unexplained; why its chain printed nothing is open.
- Unblocks: nothing yet. Next step for A5: open these requests in the DSM and
  record the direction and dimension-type names shown for 4, 5 and 2.

### A5.2 — Dimension point-selection, direction, and request-type enums from `AstorDetailsBase.mdf` & `AstorDetails.mdf`

- Date / operator: 2026-11-10 / Mark Hubrich (`samples/AstorDetailsBase.mdf`
  and `samples/AstorDetails.mdf` from Advance Steel 2026).
- AS build: Advance Steel 2026 (file version 904).
- File(s): `samples/AstorDetailsBase.mdf` (lookup tables) and
  `samples/AstorDetails.mdf` (48 tables; 373 `DetViewDimPointSelection` rows,
  398 `DetViewDimRequestLinear` rows, 778 `DetViewDimStrategyItems` rows).
- Operation: attached working copies of `AstorDetailsBase.mdf` and
  `AstorDetails.mdf` in the SQL Server 2019 scratch container, read the
  authoritative lookup tables from `AstorDetailsBase.mdf`, and cross-tabulated
  them against the 373 `DetViewDimPointSelection`, 398 `DetViewDimRequestLinear`,
  and 778 `DetViewDimStrategyItems` rows in `AstorDetails.mdf`.
- Observed:
  - **`PointGeometricRestrictions` & `MpGeomRestriction` (`AstorDetailsBase.DetVwDimGeomRestrictions`):**
    `0` = ANY (`Any`), `1` = Left, `2` = Right, `4` = Below (`Bottom`),
    `5` = BelowLeft (`BottomLeft`), `6` = BelowRight (`BottomRight`),
    `8` = Above (`Top`), `9` = AboveLeft (`TopLeft`),
    `10` = AboveRight (`TopRight`), `11` = Left Extreme (`Leftmost`),
    `12` = Right Extreme (`Rightmost`), `13` = Top Extreme (`Topmost`),
    `14` = Bottom Extreme (`Bottommost`), `15` = LeftRightExtremes
    (`Left & Right Extremes`), `16` = TopBottomExtremes
    (`Top & Bottom Extremes`) — 186 / 186 two-part position suffixes in
    `AstorDetails.DetViewDimPointSelection` match with 0 contradictions.
  - **`PointType` (`AstorDetailsBase.DetViewDimPointtype`):**
    `0` = ANY (`All`), `1` = ObjExtents (`Extreme`), `2` = ObjContour (`Contour`),
    `3` = ObjNotches (`Inside processings`), `4` = AllHoles (`Holes`),
    `5` = AllConnParts (`Attached parts`),
    `8` = ObjNotches as subobjects (`Inside processings (each)`),
    `9` = System, `10` = Center,
    `11` = BentBeam Interior (`Inside (curved/bent beam)`),
    `12` = BentBeam Exterior (`Outside (curved/bent beam)`),
    `14` = Mainpart CollisionExtents (`Assembly overall`),
    `15` = StencilPoint (`Templates reference point`),
    `16` = Development lines, `17` = MedianLine (`Median`),
    `19` = Beam ends processings (`End processings`),
    `20` = HelperLine (`Helper line points`),
    `21` = Environment system points, `22` = Environment median points,
    `23` = Environment contour points, `24` = Camber points;
    **`+1000` (`1000..1023`) encodes `"as reference"` (`Ref.`)**.
  - **`VisibilityStatus` (`AstorDetailsBase.DetailVisibilityStatus`):**
    `0` = Default, `1` = Visible, `2` = Visible and Hidden, `3` = Hidden.
  - **`DepthPosition` (`AstorDetailsBase.DetailDepthPosition`):**
    `0` = Any, `1` = BothSides-CenterFront, `2` = BothSides-CenterRear,
    `3` = Front (entirely), `4` = Rear (entirely), `5` = BothSides-Center,
    `6` = Both Sides, `7` = Front (by center), `8` = Rear (by center).
  - **`GeometricRestrictions` (`AstorDetailsBase.DetGeometricRestrictions`):**
    `0` = All, `1` = Linear (`Li`), `2` = NotLinear (`NLi`),
    `3` = Top (`Tv`), `4` = Front+Side/Front (`Fr+Side`),
    `5` = Side/Width (`Side`), `6` = Top+Front/Length (`Tv+Fr`),
    `7` = Front/Length (`Fr`), `8` = Top+Side/Width,
    `9` = Linear Front (`Li+Fr`), `10` = Linear Top (`Li+Tv`),
    `11` = Linear Side, `12` = Non Linear Front,
    `13` = Non Linear Top (`NLi+Tv`), `14` = Non Linear Side.
  - **`ReferenceAxis` & `MPReferenceAxis` (`AstorDetailsBase.DetailReferenceAxis`):**
    `0` = Relative to dimensioning line direction,
    `1` = Relative to object direction.
  - **`ParentRelativePositonRestriction` (`AstorDetailsBase.DetVwDimParentRelaPosRestriction`):**
    `0` = No restriction (`Any`), `1` = Object attached to top flange (`Top Flange`),
    `2` = Object attached to bottom flange (`Bottom Flange`),
    `3` = Object attached to flanges (`Flanges (Both)`),
    `4` = Object attached to web (`Web`).
  - **`DetViewDimRequestLinear.Direction` (`AstorDetailsBase.DetRequestLinearDirection`):**
    `0` = `viewX` (`x-orientation of the view`),
    `1` = `viewY` (`y-orientation of the view`),
    `2` = `objectX` (`x-axis of an object`),
    `3` = `objectY` (`y-axis of an object`),
    `4` = `main part X` (`x-axis of a main part` — confirms A5.1),
    `5` = `main part Y` (`y-axis of a main part` — resolves A5.1's Direction 5),
    `6` = `Bent Y` (`y-axis CurvedBeam`),
    `7` = `Bent X System` (`x-axis CurvedBeam system`),
    `8` = `Bent X Inner` (`x-axis CurvedBeam inner`),
    `9` = `Bent X Outer` (`x-axis CurvedBeam outer`),
    `10` = `Internal direction linear`,
    `11` = `MinusViewX` (`Negative x-orientation of the view`),
    `12` = `MinusViewY` (`Negative y-orientation of the view`),
    `13` = `MinusObjectX` (`Negative x-axis of an object`),
    `14` = `MinusObjectY` (`Negative y-axis of an object`),
    `15` = `MinusMainpartX` (`Negative x-axis of a main part`),
    `16` = `MinusMainpartY` (`Negative y-axis of a main part`),
    `17` = `Internal direction angle`,
    `18` = `Internal bolt/hole direction X`,
    `19` = `Internal bolt/hole direction Y`.
  - **`DetViewDimStrategyItems.Type` (`AstorDetailsBase.DetRequestTypes`):**
    `1` = Radial, `2` = Linear, relative (confirms A5.1),
    `3` = Arc length, relative, `4` = Arc length, relative and absolute,
    `5` = Arc length, absolute, `6` = Arc angle, relative,
    `7` = Arc angle, relative and absolute, `8` = Arc angle, absolute,
    `9` = Linear, relative and absolute, `10` = Linear, absolute,
    `11` = Angle, `12` = Slope triangle,
    `13` = Arc length, relative and absolute from end,
    `14` = Arc length, absolute from end,
    `15` = Arc angle, relative and absolute from end,
    `16` = Arc angle, absolute from end,
    `17` = Linear, relative and absolute from end,
    `18` = Linear, absolute from end, `19` = Linear, ordinate,
    `20` = Linear, ordinate and relative, `21` = Level, absolute,
    `22` = Level, absolute and relative,
    `23` = Slope triangle, horizontal, `24` = Slope triangle, vertical,
    `25` = Slope triangle, smallest edge, `26` = Slope triangle, longest edge.
- Verdict: **pass** for all values above.
- Unblocks: **Issue #11 (`TODO` E1b & E1)** — verified label tables wired into
  `catalog_studio/utils/dim_explain.py` (`basis = 'data'`), plus `Number of Points`
  and `Point1..15` dropdown editing and validation on `DetViewDimRequestLinear`.

### A6.1 — Export from a SQL Server 2022 scratch container fails to import

- Date / operator: 2026-11-03 / Mark Hubrich (import), file versions read in
  a scratch container.
- AS build: Advance Steel 2026 (build not recorded).
- File(s): `Marks 6 - Railing (Mp is Handrail)` style export.
- Operation: Drawing Style Manager → Import Drawing Styles on a file exported
  by Catalog Studio.
- Expected: the style list fills.
- Observed: "Import/Export error — Source database is older than Release
  5.1!". `DBCC CHECKPRIMARYFILE`: the original AS export is file version
  **904** (SQL Server 2019); after attaching to `mssql/server:2022` it is
  **957**. The same file attached, edited and detached on
  `mssql/server:2019-latest` stays **904**. All sample catalogs in
  `samples/` and `raw_files/` are 904.
- Verdict: **fail** on 2022, cause found. Attach and create now refuse when the
  server or the file is newer than 904 (`db.require_as_compatible`).
- Unblocks: re-run this import with a file exported from a 2019 container to
  close A6.
### A6.2 — Scratch container rebuilt on 2019; attach path re-verified

- Date / operator: 2026-11-03 / repair of the local scratch environment.
- Why: the `hilti-scratch-sql` container had been created from
  `mssql/server:2022-latest` (file version 957). After A6.1's guard landed,
  every attach was refused, so detached databases could not be brought back.
- Done: the 2022 container and its files were removed, and the container was
  recreated from `mcr.microsoft.com/mssql/server:2019-latest` on
  `127.0.0.1:1433` (same name, `--restart unless-stopped`, configured SA
  password). Only 904 files were kept behind.
- Second defect found during the rebuild: copying a file into
  `/var/opt/mssql/attach` chowned it to `mssql:mssql`, but the 2019 image has
  no `mssql` group (user `mssql` runs with gid 0), so the copy step failed with
  "invalid group" before SQL Server saw the file. `docker_ops` now sets the
  owner only (`chown mssql`), which works on both images.
- Verified end to end on the rebuilt server: `server_file_version()` reports
  **904** and `compatibility_problem()` returns `None`; `samples/A325TC.mdf`
  (904) attaches, `guess_catalog_type` reports **bolt**, 10 tables are listed,
  the database detaches cleanly, and `DBCC CHECKPRIMARYFILE` on the same file
  afterwards still reads **904**. The temporary copy was removed, leaving the
  container with no attached databases.
- Verdict: **pass** for the environment (2019 server, attach/detach, file
  version preserved). A6 stays open: the Advance Steel import itself has not
  been re-run.
### A6.3 — A 904 export is refused too, so the SQL file version is not the whole story

- Date / operator: 2026-11-03 / same railing style, after the scratch container
  was rebuilt on SQL Server 2019 (A6.2).
- What was imported: `marks_rail.mdf` + `marks_rail_log.ldf`, exported by
  Catalog Studio from the 2019 container at 2026-11-03 09:59.
- Observed: Advance Steel reports the same *"Source database is older than
  Release 5.1!"* it gave for the 2022 (957) export in A6.1. The file itself is
  **904**: `DBCC CHECKPRIMARYFILE` reads version 904, it attaches and detaches
  cleanly on the scratch 2019 server, `compatibility_level` is 120 (identical
  to the working `samples/A325TC.mdf`), and its `DbVersion` table lists schema
  versions per detail table (`DetObjAnnotationStrategy` = 2, the rest = 1).
- Reading: A6.1's conclusion covered only one cause. A file that is 904 can be
  refused as well, so the message is not a reliable statement about SQL Server
  file version — Advance Steel compares something else (most likely the
  per-table schema release in `DbVersion`) and words every mismatch as
  "older". Do not treat 904 as proof that an export will import.
- Next experiment: export the same style (and one stock style) **directly from
  Advance Steel 2026's Drawing Style Manager**, then compare that file's
  `DbVersion` and table list with ours. That isolates "our export is wrong"
  from "this style library predates AS 2026".
- Verdict: **open**. A6.1's fix (2019 container) removes one real hazard but
  does not close A6.
- Follow-up (same day): a second style export attached for comparison
  (`Beam`) has the same 45 tables and identical `DbVersion` rows as both the
  railing style and our re-export of it, and `compatibility_level`, state and
  page-verify options match. Catalog Studio's export is therefore a faithful
  round trip of what Advance Steel produced — the refusal is not caused by
  anything this tool writes. The remaining split is "this style library predates
  what AS 2026 accepts" versus "AS refuses re-imports of its own export here";
  importing an AS-produced file straight into AS still decides it.

### A6.4 — Two databases were attached on one physical file

- Date / operator: 2026-11-03 / found while exporting a copy of `mark_rail`.
- Observed: `sys.master_files` showed `Beam` and `mark_rail` both pointing at
  `/var/opt/mssql/attach/Marks_6_-_Railing_Mp_is_Handrail.mdf` (with different
  log files). Taking one online failed with `FCB::Open ... OS error 5 (Access is
  denied)` and left it `RECOVERY_PENDING`, undetachable (`5173`: files do not
  match the primary file).
- Cause: attach copied the staged upload into the container under its uploaded
  filename, so attaching the same file twice under two database names gave both
  databases the same `mdf`. SQL Server can only open a database file for one
  database at a time; the second one gets the access error.
- Fixed: attach copies in as `<db>.mdf` / `<db>_log.ldf`, so every database owns
  its files (`tests/test_attach_files.py`).
- Repair: the wedged duplicate was dropped, and one copy was re-attached from
  its own export pair (its own files, 45 tables, ONLINE). No user data was lost;
  the style database had been exported minutes earlier.
- Verdict: **fixed** (code + tests). This also explains the 16:16 export
  failure that A6.3 was investigating.

### A6.5 — The scratch container rewrites the log to 4 KB sectors

- Date / operator: 2026-11-03 / after A6.4.
- Observed: importing `column.mdf`, exported by Advance Steel itself and never
  opened by Catalog Studio, gives **no error**. The same style exported through
  the scratch container is refused.
- Difference found: every log file attached to the container is rewritten
  ("The tail of the log ... rewritten to match the new sector size of 4096
  bytes") — confirmed for `Marks_6_-_Railing`, `ladder`, `zz_off`,
  `zz_root_ladder`, `zz_i` and `column` itself. Advance Steel's own logs are
  512-byte-sector files; the container's disk is 4 KB, so any `.ldf` that has
  been attached here leaves as a 4 KB-sector log. The `.mdf` differs only in
  SQL bookkeeping (12 720 bytes across 71 of 920 pages, no row or schema change).
- Reading: the rewritten `.ldf` is the one artefact a round trip creates that
  Advance Steel never produces itself, and a mismatched log is enough to make an
  attach fail — which AS reports with the same generic "Source database is older
  than Release 5.1!" message it used for the 2022 files.
- Next experiment: import the exported `.mdf` **without any `_log.ldf` beside
  it**, so the target instance rebuilds the log at its own sector size. If that
  imports, `Export a copy` should stop shipping the log (or ship it with a
  warning).
- Verdict: **open**, prime suspect identified.

### A6.6 — The log is not the cause; the round-tripped mdf is

- Date / operator: 2026-11-03, after A6.5.
- Observed: Advance Steel imports `column.mdf` **with no log file beside it**
  without error — so it rebuilds the log itself, and the 4 KB-sector `.ldf` the
  scratch container writes cannot be what it rejects. The same test with
  `mark_rail.mdf` (a file that has been through the container) fails with the
  usual "older than Release 5.1".
- Difference now isolated to the `.mdf` written by the container. A round trip
  of the known-good file changes 12 720 bytes over 71 of 920 pages: 40 data
  pages (3 826 body bytes), 29 index pages (7 975 body bytes), the boot page and
  one PFS page. Attaching a database created by SQL Server 2014
  (`dbi_createVersion` 782) to this 2019 instance lets SQL upgrade/reorganise
  catalog pages, which is the kind of change Advance Steel may read as an
  unexpected release.
- Next experiment: import a round-tripped **but unedited** copy of
  `5 - Column` (`as-import-test-roundtrip/column.mdf`). Accepting it means the
  edit path is at fault; rejecting it means no file that passes through this
  container can be imported, whatever was edited.
- Verdict: **open**, narrowed to the mdf.

### A6.7 — Content survives; the container's page bookkeeping does not

- Date / operator: 2026-11-03, after A6.6.
- Observed: a round-tripped **unedited** copy of `5 - Column` is refused by
  Advance Steel, while the same database exported by AS is accepted. Data is
  untouched by the round trip: `CHECKSUM_AGG(BINARY_CHECKSUM(*))` and row
  counts are identical for **all 45 tables** between a pristine attach and a
  round-tripped attach of the same file.
- What does differ: 71 of 920 pages (40 data pages, 29 index pages, boot page,
  one PFS page) and, on the boot page, **18 bytes** — page-header LSN/checksum
  plus a handful of DBINFO fields. `dbi_version`, `dbi_createVersion`,
  `dbi_status`, `dbi_dbccFlags`, `dbi_cmptlevel` and the collation are all
  unchanged.
- Reading: the exported file is semantically the same database, but it carries
  bookkeeping (recovery/LSN state) written by this container's SQL Server that
  AS's own export never has. That is the only remaining explanation for the
  refusal, and it means any file that passes through the scratch server is
  suspect regardless of what was edited.
- Next step to test: have the **user's** SQL Server attach and detach the
  exported file, so the bookkeeping is written by the instance AS trusts, then
  import. If that works, the round trip has to hand over a `.bak` plus a
  documented restore-and-detach instead of raw mdf/ldf.
- Verdict: **open**; export format (raw files) is the problem, not the data.

### A6.8 — The control works, so the bytes are decisive

- Date / operator: 2026-11-03, after A6.7.
- Control: an exact byte copy of the known-good export (different filename,
  `cmp`-verified) imports without error, so the earlier accept/reject results
  are reproducible and the difference really is in the file bytes.
- Since all 45 tables are value-identical either way, the candidate is the boot
  page: a round-tripped file whose boot page (page 1) is restored byte-for-byte
  from Advance Steel's own export attaches cleanly here
  (`FOR ATTACH_REBUILD_LOG`, state ONLINE), so the patch is structurally valid.
- Next experiment: hand that patched file to Advance Steel. Accepting it pins
  the refusal to boot-page state, and the fix is to re-apply the original boot
  page on export (capture it when the file is attached, restore it when the
  copy is written). Rejecting it means the difference lies in data/index page
  bookkeeping and the export has to be rebuilt another way.
- Verdict: **open**, narrowed to the boot page.

### A6.9 — Boot page cleared; the difference is page bookkeeping

- Date / operator: 2026-11-03, after A6.8.
- Observed: the round-tripped file with Advance Steel's own boot page restored
  is still refused. The boot page is therefore not what AS reads.
- What is left: 40 data pages and 29 index pages rewritten by this container's
  SQL Server (page checksums, LSNs, row slot layout) while every one of the 45
  user tables holds identical values. No SQL command restores those pages to
  the shape a Windows instance writes, and hand-patching them would mean
  recomputing page checksums.
- Consequence: exports from the Docker/WSL scratch server cannot be imported by
  Advance Steel on this machine, whatever was edited. A Windows SQL Server for
  the scratch instance (separate from AS's own) is the only path left that
  keeps AS's database untouched.
- Verdict: **open, blocked on environment**. A6 stays open until an export from
  a Windows-hosted scratch instance is imported.

### A6.10 — Advance Steel refuses Linux file paths stored in the mdf

(Numbered after A6.5–A6.9 in the local investigation log, which established
that data, schema release, compatibility level, boot page, line endings and
the `.ldf` were all identical or irrelevant, and that one unedited
attach/detach cycle was enough to be refused.)

- Date / operator: 2026-11-03 / Mark Hubrich (imports); files built in a
  `mssql/server:2019-latest` scratch container.
- AS build: Advance Steel 2026 (build not recorded).
- File(s): `Marks 6 - Railing (Mp is Handrail)` style export, original pair.
- Operation: two unedited round trips of the same file, each under a name
  never imported before, then Drawing Style Manager → Import:
  - **A** attached as `/var/opt/mssql/attach/RT.mdf` (how the app attached
    until now);
  - **B** attached as `C:\var\opt\mssql\attach\W2.mdf` (SQL Server on Linux
    maps `C:\` to its root, so it is the same file).
- Expected: if the stored file path is the cause, A refused and B accepted.
- Observed: the paths the mdf records (`DBCC CHECKPRIMARYFILE (file, 3)`):
  original `S:\AS-Anchors\Marks 6 - Railing (Mp is Handrail).mdf`, A
  `/var/opt/mssql/attach/RT.mdf`, B `C:\var\opt\mssql\attach\W2.mdf`; both
  904; A and B differ in 322 bytes. **B imported; A did not.**
- Verdict: **pass** for B. Advance Steel rejects a file whose stored paths are
  not Windows paths and reports it as "Source database is older than Release
  5.1!". Fresh names alone (A) did not help, so reused names were not the cause.
- Change: `db.attach_database` / `create_empty_database` give SQL Server
  `C:\...` paths; `db.ensure_windows_file_paths` re-homes databases attached
  the old way (MODIFY FILE + offline/online) before **Export a copy** and
  **Detach & Export**; `get_physical_files` converts back for `docker cp`.
  Checked live: a new attach stores `C:\...`, an old-style database is re-homed
  and stays online, both survive detach.
- Unblocks: A6 once an *edited* export made through the app imports.

### A6.11 — Automated SQL Server 2019 export/detach round trip and pair integrity

- Date / operator: 2026-12-30 / automated verification run (Crush) on the
  local scratch container; live Advance Steel 2026 import not executed.
- AS build: **not run**. Target: Advance Steel 2026 (file version **904**).
  Scratch SQL: Microsoft SQL Server 2019 (RTM-CU32-GDR) 15.0.4500.2 (X64),
  server file version **904**.
- File(s): `samples/A325TC.mdf` (`sha256:
  84d593d9ad4a05945d223689e7bd8d7b4c3e8a5f6cfed1895fff38d390a8e8be`,
  4,390,912 bytes) and `samples/A325TC_log.ldf` (`sha256:
  55a8b88e659dfda5f78e630b2d70e4bd83f91d904d9fc052136eb7ff3df3b38f`,
  1,572,864 bytes), copied as disposable scratch files
  `A6ScratchVerify.mdf` / `A6ScratchVerify_log.ldf`; reattach checks used
  `A6ReattachVerify`. All scratch databases/files were removed afterwards.
- Operation: preflight `db.require_as_compatible`; attach the scratch copy;
  snapshot all 10 table row counts/`CHECKSUM_AGG(BINARY_CHECKSUM(*))`; edit
  `BoltsDiameters.RunName` for key 12.7 from `' 1/2 inch'` to
  `' 1/2 inch A6-VERIFY'`; POST `/db/A6ScratchVerify/export-copy` with CSRF;
  copy the exported pair back into the container and reattach it as
  `A6ReattachVerify`; POST `/db/A6ScratchVerify/detach` with CSRF; copy that
  pair back and reattach again. Both reattached databases were checked with
  `DBCC CHECKDB (...) WITH NO_INFOMSGS, ALL_ERRORMSGS`.
- Expected: both exported files present and non-empty, file version 904,
  Windows-form stored paths, pair attaches cleanly as the same database with
  identical edited table contents, source files unchanged, existing attached
  databases and exports untouched.
- Observed:
  - **Preflight:** `require_as_compatible` returned `{'server': 904,
    'file': 904}`. Attached scratch catalog was `bolt`, 10 tables
    (`BoltsDiameters` 9, `BoltsDistances` 27, `ScrewNew` 27, `SetBolts` 320,
    `SetNutsBolts` 27, `SetOfBolts` 27, `Sets` 3, `Sources` 3, `Standard` 1,
    `StrengthClass` 1), compatibility level 120, `ONLINE`, selected files at
    `C:\var\opt\mssql\attach\A6ScratchVerify.mdf` and
    `A6ScratchVerify_log.ldf`. Baseline `DBCC CHECKDB` executed without errors.
  - **Export a copy (POST with CSRF):** HTTP 200,
    `Content-Disposition: attachment; filename=A6ScratchVerify.mdf`; the
    downloaded mdf bytes equalled the exported mdf. Both files were present in
    `exports/` (mdf 4,390,912 bytes, `sha256:
    4048a4de4d33a87edec6e564faa3f603f9c1709deb452c47347d2a07466bbb3c`;
    ldf 1,572,864 bytes, `sha256:
    d2b96acce220d4cc2a3827b34399eaa0a944933d87a4cea234e0a69b810e6541`),
    with no `.tmp` leftovers. The database remained attached/online and its
    edited table checksums were unchanged. Exported mdf file version was
    **904**. `DBCC CHECKPRIMARYFILE(..., 3)` listed both files from the same
    primary file with logical names `ExportBolts` / `ExportBolts_log` and
    Windows paths `C:\var\opt\mssql\attach\A6ScratchVerify.mdf` /
    `A6ScratchVerify_log.ldf`. Reattaching the exported pair as
    `A6ReattachVerify` succeeded `ONLINE` at compatibility 120; all 10 table
    row counts/checksums matched the edited scratch database (including
    `' 1/2 inch A6-VERIFY'`) and `DBCC CHECKDB` executed without errors.
  - **Detach & Export (POST with CSRF):** HTTP 302; `A6ScratchVerify` was no
    longer attached. Both files were present in `exports/` (mdf 4,390,912
    bytes, `sha256:
    b4fdd6e269559c9d86930577e36d08957287095f9c379b8c1b685926cf22dcea`;
    ldf 1,572,864 bytes, `sha256:
    11537fe7bc3d64d604128f968ced60f5843f155dfb8a53cd8b9eaa5522601bc9`),
    with no `.tmp` leftovers; the container copies remained on disk. Exported
    mdf file version was **904**; reattaching the detached pair succeeded and
    matched every edited table checksum, with `DBCC CHECKDB` clean.
  - **Source/workspace integrity:** source `samples/A325TC*` SHA-256 values
    were identical before and after both exports. The attached database list
    before and after was identical (7 pre-existing databases untouched), no
    scratch files/databases were left behind, and `catalog_studio/exports/`
    contents were not touched (the test used a temporary export directory).
  - **Audit fixes (with tests):** the drawing-style editor's Detach & Export
    form was missing its hidden `csrf_token` and would always fail the central
    CSRF guard; it now carries the token. Export a copy / Detach & Export now
    write both halves to temporary names, verify both are present and
    non-empty, then replace the matched pair; a failed or empty half leaves the
    previous exported pair untouched (`tests/test_export_copy.py`).
  - **Historical problems investigated:**
    - Log-file reports: A6.5/A6.6 showed the SQL Server 2019 container
      rewrites `.ldf` files to 4 KB sectors and Advance Steel rebuilds the log
      from the `.mdf`, so the log itself is not the importer's refusal cause.
      Autodesk's KB for *"Source database is older than Release 5.1!"* also
      lists **temporary files left from a previous import attempt** in the
      database folder as a cause; delete those AS-created leftovers before
      retrying. The new pair writer prevents a mixed old/new half in
      `exports/`, and the manual checklist keeps the matched pair together.
    - `ASSettings_User.xml` reports: this is Advance Steel's user-settings XML
      at `C:\ProgramData\Autodesk\Advance Steel 2026\<language>\ASSettings_User.xml`
      (for example `...\USA\`), not catalog data. Autodesk KB documents an
      invalid state after a crash causing Advance Steel to hang or Management
      Tools not to open; recovery is to close Advance Steel, rename/delete
      `ASSettings_User.xml`, and restart Advance Steel so it recreates defaults.
      Catalog Studio never writes this file; it cannot be reproduced without
      an Advance Steel install and is covered in the manual checklist.
- Evidence: values above from the local scratch SQL Server 2019 run on
  2026-12-30; tests in `tests/test_export_copy.py` and
  `tests/test_drawing_style_page.py`; manual procedure in
  `docs/a6-manual-verification.md`.
- Verdict: **pass** for the automated SQL Server 2019 export/detach portion;
  **blocked / inconclusive** for live Advance Steel 2026 import (not
  executed). An SQL Server attach/reattach is not evidence of an Advance Steel
  import.
- Unblocks: nothing final for A6; confirms exported pair completeness,
  version 904, Windows paths, pair association and source integrity at the SQL
  level. Issue #30 stays open pending Mark's manual Advance Steel 2026 test.

### A7 — DXF hand-edit diff against a real before/after pair

- Date / operator: not started.
- AS build: not recorded.
- File(s): none yet. Needed: the same detail exported as DXF before and after a
  hand edit, plus the style export that generated the first one.
- Operation: open `/detail-diff`, upload both DXFs, select the style export,
  and check the report against the edits that were actually made.
- Expected: generated entities are recognised by their AS layer prefix or AS
  XDATA; hand-added dimensions are reported as hand-made; each added chain
  names the correct feature, direction, side and clearance; existing requests
  are offered; a scale change is recognised.
- Observed: not run. `tests/test_dxf_compare.py` proves the parser and diff on
  synthetic ASCII DXF fixtures, which is not evidence about an Advance Steel
  export. The layer-prefix and AS XDATA rules are inferred, not verified.
- Evidence: none.
- Verdict: inconclusive (not started).
- Unblocks: issue #15 Phase 1 acceptance and Phase 2 (apply to a copy).
