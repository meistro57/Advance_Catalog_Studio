# Changelog

All notable changes to **Advance Steel Catalog Studio** are documented in this file.
Versioning follows [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`); the canonical version string lives in [`VERSION`](VERSION) and is exposed in the application via `config.APP_VERSION`.

## [Unreleased]

### Fixed
- **Failure-recovery regressions and hardened rollback (`#31`, `H3`)**: added deterministic fault-injection tests (`tests/test_failure_regressions.py`) for add-diameter mid-statement failures (bolt and anchor), drawing-style save/rule failures, detach `MULTI_USER` recovery, export MDF/LDF copy and replacement failures, snapshot cleanup, staging-purge confirmation/CSRF and connection cleanup. Export pair replacement now backs up and restores the previous complete pair if the second replacement fails; drawing-style multi-row saves and rule deletes are transactional; snapshot failures clean up container, host and temporary files; failed purge entries are reported without a misleading success flash; targeted connection/cursor leaks and rollback masking were fixed on the covered exception paths.
- **Export/detach pair integrity and A6 evidence (`#30`, `A6.11`)**: Export a copy and Detach & Export now write both halves to temporary files and replace the matched `.mdf`/`_log.ldf` pair only after both copies are present and non-empty, so a failed copy leaves the previous pair untouched. The drawing-style editor's Detach & Export form now carries its CSRF token. Recorded the automated SQL Server 2019 export/detach round trip (file version 904, Windows paths, pair reattach/CHECKDB, unchanged sources) in `docs/verification-log.md` A6.11 and added the numbered live Advance Steel 2026 checklist in `docs/a6-manual-verification.md`; live AS import remains open for Mark's verification.
- **Shear-stud workflow guidance (`#29`)**: the bolt-diameter add-diameter redirect now sends shear-stud catalogs to the Shear Stud Browser and explains the supported preview-then-apply transactional clone workflow instead of calling the browser read-only. Browser, preview and clone-proposal copy distinguish preview, apply (CSRF-checked, snapshot first) and read-only delivered-library copies, with protected libraries able to preview but not apply.
- **Centralized safe SQL identifier validation and quoting (`#28`)**: added `utils/sqlident.py` with strict database-name validation, catalog table/column validation that preserves legitimate Advance Steel names with spaces/parentheses, and bracket quoting. `db.py`, `drawing_styles.py` and `snapshots.py` now validate and quote dynamic identifiers at the SQL boundary (including names read from attached catalog metadata), reject unsafe inputs before execution, and keep values parameterized. Attach/create also refuse already-attached database names without clearing their metadata write guard.
- **Runtime metadata sidecar is atomic and fails closed (`#27`)**: `catalog_studio/catalog_metadata.json` is now git-ignored/untracked runtime state written through a same-directory temp file with flush/fsync and atomic replace (temp cleanup on failure, lock preserved). Ordinary catalogs omit the `library` key, reused names clear stale library flags before attach/create, and missing/corrupt/incomplete metadata blocks writes instead of bypassing delivered-library protection. A metadata save failure after SQL Server attachment rolls the attachment back (detached) and reports the outcome.
- **Attach trusted staged pairs only (`#26`)**: `/attach` now resolves the submitted base/MDF/LDF selection against the canonical server-side staging inventory using the staging containment rules, rejecting missing, stale, mismatched, symlinked, non-regular and path-escaping files before any file copy or SQL Server attach. Attach still honours CSRF, the SQL Server 2019 / file version 904 guard, delivered-library read-only protection and duplicate attachments under different database names.
- **Safe startup defaults (`#25`)**: manual runs and the Compose host port default to loopback with the Flask debugger off, with explicit opt-in for LAN access and refusal of the interactive debugger on non-loopback binds.

### Added
- **Self-contained Docker stack**: `Dockerfile`, `docker-compose.yml` and `.dockerignore` run the app alongside its own SQL Server 2019 on a private network; SQL Server's port is not published to the host and the app gets no Docker socket, disabling external database use. `CATALOG_STUDIO_LOCAL_SQL=1` switches `utils/docker_ops.py` to direct shared-volume file operations and a TCP reachability check, while host installs keep the existing Docker-CLI mode. Database connection settings and runtime paths are environment-overridable in `config.py`, and dashboard messages plus the snapshot restore plan adapt to local mode.

## [0.7.2] - 2026-11-19

### Fixed
- **Object sets library ran off the pane (`#22`)**: in the drawing-style editor the Object sets table now scrolls inside its pane, the `RunName` field keeps a readable width, and the member badges wrap between entries instead of being clipped at the right edge. A rendered-page regression test pins the scroll container, field width and wrap point.

### Changed
- **Write-back is off the current plan**: new write paths that would add data to an Advance Steel database are parked in `TODO.md` (`[·]`): bolt-set Phase 3, anchor editing, arranger strategy editing, selective deep copy, batch presentation replacement, applying the hand-edit plan and the snapshots for those future batch writes. Delivered writes remain supported and tested. Roadmap docs, issue comments and the verification notes now say so.
- **Issue status review**: recorded the delivered Phase 1-2 bolt-set viewer scope and the remaining Phase 3 work on issue #1, and the shipped Phase 1 detail-diff scope with the outstanding A4/A7 prerequisites on issue #15. Fixed the duplicated `G` labels in the TODO housekeeping section.

## [0.7.1] - 2026-11-11

### Fixed
- **Delivered `AstorDetailsBase.mdf` attachments stayed writable**: `library_kind()` did not recognise the filename, so the attach route recorded no library and `_blocked_write()` allowed edits on a delivered Advance Steel lookup library. It is now treated as read-only like the other `Astor*` libraries, and the existing metadata entry is repaired.

## [0.7.0] - 2026-11-10

### Added
- **Shear-Stud Transactional Clone Apply, New-Catalog Template & Imperial Support (`#4` — `A3.1`, `D1`, `D2`, `D5`)**:
  - Verified the 7-table connector schema (`ConnectorStandard`, `ConnectorMaterial`, `ConnectorDiameters`, `ConnectorDistances`, `ConnectorRelations`, `SetBolts`, `Sources`), `ConnectorRelations.Key` (`INT NOT NULL`, non-identity, sequential `max(Key)+1`), and `SetBolts.Type = 2` across both metric (`Nelson H4L`) and imperial (`Nelson H4L-Inch`) Advance Steel 2026 exports (`docs/verification-log.md` `A3.1`).
  - Added `shear_studs.apply_clone()` and `POST /db/<db>/shear-stud-browser/clone-apply` (`D1`) with fail-closed pre-change snapshot (`snapshots.create_snapshot`) and single-transaction insert across `ConnectorDiameters` → `ConnectorDistances` → `ConnectorRelations` → `SetBolts`.
  - Added `"shear stud"` (`Shear Stud Catalog`) to `CATALOG_TEMPLATES` in `utils/schema_templates.py` (`D2`) with baseline `Nelson H4L` seed data.
  - Added imperial `RunName` (`parse_imperial_run_name`, e.g. `'   1/4 inch'`) and imperial `SetBolts.Name` (`expected_imperial_stud_name`, e.g. `'Nelson H4L 1/4 x 1 1/8'`) support in `utils/shear_studs.py`, plus the `#exportChecklist` pre-export readiness section on `/db/<db>/health` (`D5`).

## [0.6.0] - 2026-11-10

### Added
- **Decoded Dimension Point-Selection, Direction, and Request-Type Enums (`#11` — `E1b` / `A5.2`)**: Decoded `DetViewDimPointSelection` (`PointType` including `+1000` for `"as reference"`, `PointGeometricRestrictions`, `MpGeomRestriction`, `VisibilityStatus`, `GeometricRestrictions`, `ParentRelativePositonRestriction`), `DetViewDimRequestLinear.Direction`, and `DetViewDimStrategyItems.Type` across delivered `AstorDetails.mdf` (`docs/verification-log.md` `A5.2`) and wired verified label tables into `utils/dim_explain.py` and `templates/drawing_style.html`.
- **Dimension Point Selection Editing & Validation (`E1`)**: Added inline `Number of Points` and `Point1..15` dropdowns on each dimension chain card in `/db/<db>/drawing-style` along with `drawing_styles.validate_dim_request_points()` to validate point counts and `DetViewDimPointSelection.Objects` references on save and in `integrity_report()`.

## [0.5.1] - 2026-11-10

### Added
- **Shear-Stud Per-Record Detail Panel & Deeper Validation (`#4` — `D3`, `D4`)**: Added `shear_studs.stud_detail()` and `stud_svg()` so selecting a stud length in `/db/<db>/shear-stud-browser` renders a 2D schematic elevation SVG, source table/column traceability table, and composite-PK raw-row links (`/db/<db>/SetBolts/edit/<token>`), plus validation checks for cross-catalog duplicate names (`duplicate_stud_name`), implausible steel weights (`weight_implausible`), non-monotonic weights vs length (`weight_non_monotonic`), and invalid/orphan distance rules (`invalid_distance_rule`, `orphan_distance`).

## [0.5.0] - 2026-11-10

### Added
- **Fractional-Inch / `mm` Dimension Toggle (`#18`)**: Added **Fractional in** (`1/16"` reduced fractions with `≈` markers) and **`mm`** toggle buttons in both the **Bolt-Set Viewer** (`/db/<db>/bolt-set-viewer`) and **Anchor Configurator** (`/db/<db>/anchor-configurator`), switching 3D dimension callouts, 2D profile sketches (`utils/bolt_profile.py`), dropdown labels, and component/geometry tables between imperial fractions and millimetres.
- **Interactive Anchor Bolt Projection Control (`#19`)**: Added a live **Bolt projection from concrete** input, a **`4″ Typical`** (`101.6 mm`) preset button, and a **Catalog default** reset in the Anchor Configurator (plus `projection_mm` pass-through to the printable Fabrication Detail Sheet) to preview custom projections and resulting concrete embedment depth.

### Changed
- **Renamed `"Top distance"` to `"Bolt projection from concrete"` (`#21`)**: Updated the display label for `AnchorsDefinition.TopDistance` across `utils/anchor_sets.py`, the Anchor Configurator geometry panel and 3D callouts, and `templates/fabrication_sheet.html`.

## [0.4.0] - 2026-11-10

### Added
- **Split Home Workspace (`#20`)**: Divided the home dashboard into **Fastener Management** (`#fastenerManagementZone`, industrial cobalt/steel palette) and **Drawing Style Management** (`#drawingStyleManagementZone`, drafting-studio teal palette) above a shared ingest/staging/export dock, and applied `body.cs-style-workspace` across drawing-style pages.
- **Remove Diameter Wizard (`#17`)**: Added `/db/<db>/remove-diameter` (`db.preview_remove_diameter` / `db.apply_remove_diameter`) to preview and cascade-delete an existing bolt or anchor diameter in child-before-parent order inside a single transaction after taking a fail-closed `COPY_ONLY` snapshot.
- **Batch Rename for Deep-Copy Prefixes (`#16`)**: Added `/db/<db>/drawing-style/rename-copies` (`drawing_styles.plan_deep_copy_rename` / `preview_deep_copy_rename` / `apply_deep_copy_rename`) to strip or replace `Copy of `, `Copy (n) of `, and `Copy (n) ` prefixes across all Drawing Style `RunName` tables in a single snapshot-backed transaction.
- **DXF Hand-Edit Diff — Phase 1 (`#15`)**: Added `/detail-diff` (`utils/dxf_compare.py`) to compare before/after ASCII DXF exports of a detail and map hand-made dimensions, labels, scales, and representations back to Drawing Style settings.
- **Application Versioning**: Added root `VERSION` file, `config.APP_VERSION`, navbar version badge, and CI checks.

## [0.3.0] - 2026-11-04

### Added
- **Export a Copy & Windows File Paths (`#14`)**: Added `/db/<db>/export-copy` for non-destructive `.mdf` downloads and `db.ensure_windows_file_paths()` so Advance Steel 2026 imports never fail with `"Source database is older than Release 5.1!"`.
- **SQL Server 2019 Version Guard**: Added `db.require_as_compatible()` to verify internal SQL file version `904` before attaching or creating databases.
- **Pre-change Snapshots & Delivered-Library Guard**: Added `utils/snapshots.py` (`COPY_ONLY` `.bak` + JSON manifest + retention pruning), read-only protection for delivered `Astor*` libraries, central CSRF guard (`docs/csrf-audit.md`), `/compare` side-by-side catalog comparison, and GitHub Actions CI.
- **Light/Dark Theme & Offline Vendor Assets**: Added `static/css/theme.css`, `static/js/theme.js`, inline SVG icons (`utils/icons.py`), and vendored Bootstrap 5.3.3, htmx 2.0.4, and Three.js r160.

## [0.2.0] - 2026-10-15

### Added
- **Drawing Style Editor, Schematic Figures & Sub-Style Usage**: Menu-driven editor (`/db/<db>/drawing-style`), htmx rule actions, SVG schematics (`utils/style_diagrams.py`), plain-language dimension cards (`utils/dim_explain.py`), and reverse-reference / orphan scan (`utils/style_usage.py`).
- **Shear-Stud Browser (`#4` Phase 1) & Catalog Health Report**: Read-only connector catalog browser (`/db/<db>/shear-stud-browser`) with inch/mm toggle and clone preview, plus cross-catalog `/db/<db>/health` report with JSON/CSV export.
- **Transactional Safety Fixes (`#7`, `#8`, `#9`, `#10`)**: Single-transaction find & replace with `text`/`ntext` cast, replace-before-insert anchor diameter cloning, validated table filters, and detach recovery.

## [0.1.0] - 2026-09-15

### Added
- **Initial Workbench (`#1`, `#2`, `#3`)**: Upload/attach/detach `.mdf`+`.ldf` pairs against disposable Docker SQL Server, guided bolt/anchor diameter cloning, Three.js Bolt-Set Viewer + 2D profile sketch + Phase 2 client assembly editor, graphical Anchor Configurator, printable SVG Fabrication Detail Sheets, and recoverable staging/export cleanup.
