<p align="center">
  <img src="docs/images/catalog-studio-console.svg" alt="Advance Catalog Studio: industrial engineering workbench banner with a dimensioned steel fastener" width="100%" />
</p>

# Advance Steel Catalog Studio

> Because handling your Advance Steel bolt, anchor, and drawing-style data should be easy.

<p align="center">
  <a href="https://github.com/meistro57/Advance_Catalog_Studio/actions/workflows/ci.yml"><img alt="CI workflow status" src="https://img.shields.io/github/actions/workflow/status/meistro57/Advance_Catalog_Studio/ci.yml?branch=main&style=flat-square&label=CI&logo=githubactions&logoColor=white" /></a>
  <a href="CHANGELOG.md"><img alt="Version 0.7.2" src="https://img.shields.io/badge/version-0.7.2-2B82A7?style=flat-square&logo=git&logoColor=white" /></a>
  <a href="https://github.com/meistro57/Advance_Catalog_Studio/issues"><img alt="Open issues" src="https://img.shields.io/github/issues/meistro57/Advance_Catalog_Studio?style=flat-square&logo=github&logoColor=white&color=457D9F" /></a>
  <a href="https://github.com/meistro57/Advance_Catalog_Studio/commits/main"><img alt="Last commit" src="https://img.shields.io/github/last-commit/meistro57/Advance_Catalog_Studio?style=flat-square&logo=github&logoColor=white&color=278D89" /></a>
  <a href="LICENSE"><img alt="MIT licensed" src="https://img.shields.io/badge/license-MIT-B59A4B?style=flat-square" /></a>
</p>

<p align="center">
  <a href="https://www.python.org/"><img alt="Python 3.12 or newer" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white" /></a>
  <a href="https://flask.palletsprojects.com/"><img alt="Flask web application" src="https://img.shields.io/badge/Flask-web%20app-39516D?style=flat-square&logo=flask&logoColor=white" /></a>
  <a href="https://www.autodesk.com/products/advance-steel/overview"><img alt="Advance Steel 2026" src="https://img.shields.io/badge/Advance%20Steel-2026-287DA1?style=flat-square" /></a>
  <a href="#2-start-the-scratch-sql-server"><img alt="SQL Server 2019" src="https://img.shields.io/badge/SQL%20Server-2019-276D85?style=flat-square&logo=microsoftsqlserver&logoColor=white" /></a>
  <a href="#2-start-the-scratch-sql-server"><img alt="Docker scratch environment" src="https://img.shields.io/badge/Docker-scratch%20DB-2077AB?style=flat-square&logo=docker&logoColor=white" /></a>
  <a href="#safety-and-limitations"><img alt="Local deployment only" src="https://img.shields.io/badge/deployment-local%20only-278C83?style=flat-square" /></a>
</p>

<p align="center">
  <a href="#why-this-exists">Why it exists</a> ·
  <a href="#project-status">Project status</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-the-web-interface-does">Workbench tour</a> ·
  <a href="#safety-and-limitations">Safety</a>
</p>

**Advance Steel Catalog Studio** is a local, browser-based workbench for inspecting, editing, repairing, creating, and exporting Autodesk Advance Steel databases stored as SQL Server `.mdf` / `.ldf` pairs: bolt and anchor component catalogs, shear-stud connector catalogs, and drawing styles exported from the Drawing Style Manager.

It replaces fragile, repetitive table-by-table editing with guided workflows that understand the relationships behind bolt diameters, bolt lengths, nuts, washers, assembly sets, grip rules, and edge distances, and behind drawing styles: view requests, representation rules, label formulas, and dimension strategies.

<p align="center">
  <a href="https://github.com/user-attachments/assets/17a5efea-1d41-43a9-bca5-90b9ff0c20df"><img src="https://github.com/user-attachments/assets/17a5efea-1d41-43a9-bca5-90b9ff0c20df" alt="Advance Steel Catalog Studio application interface (full-size screenshot)" width="900" /></a>
</p>

<details>
  <summary><strong>Explore five more workbench screenshots</strong> (click to expand, then select an image for full size)</summary>

<p align="center">
  <a href="https://github.com/user-attachments/assets/c0dd1280-9999-4d55-b9a3-fcde8f53617d"><img src="https://github.com/user-attachments/assets/c0dd1280-9999-4d55-b9a3-fcde8f53617d" alt="Additional Catalog Studio interface screenshot 2; select to inspect full size" width="45%" /></a>
  <a href="https://github.com/user-attachments/assets/c765e100-4cd8-4397-b377-74a5af8ed425"><img src="https://github.com/user-attachments/assets/c765e100-4cd8-4397-b377-74a5af8ed425" alt="Additional Catalog Studio interface screenshot 3; select to inspect full size" width="45%" /></a>
  <a href="https://github.com/user-attachments/assets/5439f833-fbac-486d-9845-122da9a9dabe"><img src="https://github.com/user-attachments/assets/5439f833-fbac-486d-9845-122da9a9dabe" alt="Additional Catalog Studio interface screenshot 4; select to inspect full size" width="45%" /></a>
  <a href="https://github.com/user-attachments/assets/d851e7e1-dfb6-49c3-9519-71d9f72d4d7c"><img src="https://github.com/user-attachments/assets/d851e7e1-dfb6-49c3-9519-71d9f72d4d7c" alt="Additional Catalog Studio interface screenshot 5; select to inspect full size" width="45%" /></a>
  <a href="https://github.com/user-attachments/assets/114a33a7-bd24-4e5b-a283-ea1ae90256fe"><img src="https://github.com/user-attachments/assets/114a33a7-bd24-4e5b-a283-ea1ae90256fe" alt="Additional Catalog Studio interface screenshot 6; select to inspect full size" width="45%" /></a>
</p>

</details>

## Why this exists

Adding a bolt diameter to an Advance Steel catalog is not a single-row operation. A usable diameter may depend on coordinated records across six tables. Miss one relationship—or store an imperial size incorrectly—and the diameter can appear in Advance Steel while its bolts disappear, fail length calculation, or break connection joints.

Drawing styles have the same problem in a different shape. One style is a chain of linked records (style → view request → representation map → rules → appearance / label strategy → label formula), and the Drawing Style Manager makes you click through a dialog for each link. Changing what a beam label says, or how deep a section looks, means hunting through nested windows.

Catalog Studio gives those databases a safer workshop:

- Work against a disposable Docker SQL Server instead of the live Advance Steel installation.
- Upload and attach existing `.mdf` / `.ldf` catalog pairs.
- Create new bolt or anchor catalog structures from scratch.
- Browse, filter, add, duplicate, edit, and delete database records.
- Clone a working bolt diameter across its related tables.
- Preview changes before applying them.
- Detect orphaned diameter records.
- Find and replace text across database tables.
- Edit a whole drawing style on one page: view titles, scale, view depth, representation rules, label formulas.
- Check every in-file reference before export.
- Detach and export the finished database pair for Advance Steel import, or
  write a copy to `exports/` and keep editing (export a fresh copy for each
  import attempt).

## Project status

Catalog Studio is an active, early-stage workshop tool built from real Advance Steel catalog investigation.

| Area | Current status |
| --- | --- |
| Validated Advance Steel version | **2026** |
| Catalog types | Bolt, anchor, shear-stud (connector) and drawing-style exports |
| Table editor raw row operations | Implemented |
| Guided bolt/anchor diameter cloning & removal | Implemented (`/db/<db>/add-diameter`, `/db/<db>/remove-diameter`) |
| Bolt-set visualizer (read-only) | 3D schematic + dimensioned 2D profile implemented (with fractional-inch / `mm` dimension toggle) |
| Bolt-set assembly editor (client preview) | Phase 2 implemented; Phase 3 write-back parked (writing to Advance Steel is off the current plan) |
| Anchor configurator (graphical viewer) | Implemented (read-only, with fractional-inch / `mm` toggle and interactive **Bolt projection from concrete** control + `4″ Typical` preset) |
| Anchor fabrication detail sheets | First vertical slice implemented (SVG + print) |
| Shear-stud (connector) catalogs | Auto-detected; family/diameter/length browser with metric & imperial (`Nelson H4L` / `Nelson H4L-Inch`) conventions, per-record detail panel & 2D SVG elevation, source table/column traceability, completeness/weight/distance validation, transactional diameter clone (`POST /db/<db>/shear-stud-browser/clone-apply` with fail-closed pre-change snapshot), and **Shear Stud Catalog** scaffolding (`CATALOG_TEMPLATES['shear stud']`, issue #4) |
| Catalog health report | Implemented (read-only, per detected catalog type: bolt, anchor, shear stud, drawing style) with JSON/CSV downloads |
| Catalog comparison (`/compare`) | Implemented (read-only: table presence, row counts, diameter coverage) |
| Detail diff (`/detail-diff`, issue #15) | Phase 1 implemented (read-only: two DXF exports + optional style export become a hand-edit report and JSON; apply path parked with the write-back scope) |
| Pre-change snapshots | Implemented for the batch writes: `COPY_ONLY` backup + manifest, explicit prune (newest N), documented manual restore |
| Delivered-library protection | Implemented (databases attached from `Astor*.mdf` are read-only) |
| Staged upload cleanup | Implemented (per-pair remove, flush, staging trash + purge) |
| CSRF protection | Every POST is checked centrally; read-only previews are the documented exceptions (`docs/csrf-audit.md`) |
| Existing catalog ingest/export | Implemented |
| New catalog scaffolding | Implemented |
| Raw table editing and filtering | Implemented (composite-key safe) |
| Drawing-style editor (Drawing Style Manager exports) | Menu-driven screens per view; style tree, representation rules (edited in place), label formulas, integrity check, schematic figures (scale, view box, clipping, dimension plan and chains), plain-language dimension request cards with verified `AstorDetails.mdf` enum labels and `Point1..15` / `Number of Points` editing (issue #11), batch deep-copy prefix rename (`/db/<db>/drawing-style/rename-copies`), read-only sub-style usage and orphan scan |
| Interface theme | Light and dark, remembered per browser; drawings stay on light paper |
| Interface assets | Bootstrap 5.3.3, htmx and Three.js vendored under `static/vendor/` (works offline); icons are inline SVG, not emoji |
| Multi-user or internet deployment | Not supported |

**Scope:** writing back to an Advance Steel database is off the current plan. The delivered write features listed above stay supported and tested; new write paths (bolt-set Phase 3, anchor editing, style branch clone, batch presentation replacement, apply the hand-edit plan) are parked.

> [!CAUTION]
> Use copies of catalog databases and keep an untouched backup. This tool can make destructive database changes by design. It is intended for local use on a trusted machine or LAN—not exposure to the public internet.

## Quick start

### Prerequisites

- Linux, or Windows with WSL2
- Docker
- Python 3.12 or newer
- An exported Advance Steel catalog `.mdf` / `.ldf` pair if you want to modify an existing catalog

### Self-contained Docker stack

To run the workbench together with its own SQL Server 2019, with no external
database and no Docker socket needed by the app:

```bash
git clone https://github.com/meistro57/Advance_Catalog_Studio.git
cd Advance_Catalog_Studio
docker compose up -d --build
```

Open [http://localhost:5050](http://localhost:5050). The compose stack runs both
containers (`app` and `db`), keeps SQL Server on a private network only (its
port 1433 is **not** published to the host, so nothing outside the stack can
use it), and stores uploads, exports, snapshots, metadata and SQL Server data
in named volumes. The app container binds `0.0.0.0:5050` inside the stack but
the published host port defaults to **loopback only** (`127.0.0.1:5050`), with
the debugger off. Override the `sa` password with `MSSQL_SA_PASSWORD` if needed;
the default matches this quick start. Stop the stack with
`docker compose down` (add `-v` to discard its volumes).

For trusted-LAN access, opt in explicitly on a single command:

```bash
CATALOG_STUDIO_BIND_ADDRESS=0.0.0.0 docker compose up -d
```

The workbench has **no authentication** and can modify catalogs: only use this
on a trusted network, never expose it to the internet, and keep SQL Server
unpublished. `CATALOG_STUDIO_HOST_PORT` changes the host port if 5050 is taken
(the container port stays 5050).

The app detects this mode through `CATALOG_STUDIO_LOCAL_SQL=1` (set by
`docker-compose.yml`): it moves catalog files directly in the shared attach
volume instead of calling the `docker` CLI, and checks SQL Server over TCP.

The manual host-based setup below still works.

### 1. Clone and install

```bash
git clone https://github.com/meistro57/Advance_Catalog_Studio.git
cd Advance_Catalog_Studio

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r catalog_studio/requirements.txt
```

### 2. Start the scratch SQL Server

Catalog Studio expects a Docker container named `hilti-scratch-sql` on `127.0.0.1:1433`. The SQL Server `sa` password must match `DB_CONFIG` in `catalog_studio/config.py`.

> [!IMPORTANT]
> **Use SQL Server 2019, not 2022 or `latest`.** Advance Steel 2026 writes and
> reads SQL Server 2019 files (internal version 904). Attaching a file to a
> newer SQL Server upgrades it permanently (2022 = 957), and Advance Steel then
> refuses the import with *"Source database is older than Release 5.1!"*.
> Catalog Studio checks the server and each file before attaching and refuses
> when the file would be upgraded.

Create the container once:

```bash
docker run -d --name hilti-scratch-sql --restart unless-stopped \
  -e ACCEPT_EULA=Y -e 'MSSQL_SA_PASSWORD=Scratch2026!Pw' \
  -p 1433:1433 mcr.microsoft.com/mssql/server:2019-latest
docker exec -u root hilti-scratch-sql mkdir -p /var/opt/mssql/attach
docker exec -u root hilti-scratch-sql chown mssql /var/opt/mssql/attach
```

Already have a 2022 container? Keep it (it holds your attached databases) and
make a 2019 one beside it under the expected name:

```bash
docker stop hilti-scratch-sql
docker rename hilti-scratch-sql hilti-scratch-sql-2022
# then the docker run command above
```

Files that were attached to the 2022 container are already upgraded and can't
go back to Advance Steel. Start again from the original Advance Steel export.

If the container already exists:

```bash
docker start hilti-scratch-sql
```

Confirm it is running:

```bash
docker ps --filter name=hilti-scratch-sql
```

Confirm it writes SQL Server 2019 files (anything but 15.x means the wrong
image, and attaches will be refused):

```bash
docker exec hilti-scratch-sql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa \
  -P 'Scratch2026!Pw' -C -Q "SELECT SERVERPROPERTY('ProductVersion') AS version"
```

If it keeps stopping after a Docker or host restart, give it a restart policy
so it comes back up on its own:

```bash
docker update --restart unless-stopped hilti-scratch-sql
```

While the container is stopped the dashboard still loads and says so; no
catalog can be attached or browsed until it is running again.

### 3. Run Catalog Studio

```bash
python catalog_studio/app.py
```

Open [http://localhost:5050](http://localhost:5050). The manual entry point
binds `CATALOG_STUDIO_HOST` (default `127.0.0.1`, loopback only) and listens on
`PORT` (default `5050`). The Flask debugger is **off** by default; enable it
only with `CATALOG_STUDIO_DEBUG=1`, and the app refuses the interactive
debugger whenever the bind host is not loopback. For deliberate LAN access from
a trusted machine:

```bash
CATALOG_STUDIO_HOST=0.0.0.0 python catalog_studio/app.py
```

There is no authentication; do not expose this port to untrusted networks or
the internet.

### Run the tests

The suite needs no SQL Server. It covers the bolt-set view model and the dimensioned
assembly profile, the shear-stud browser model and its preview-only clone proposal,
drawing-style label parsing, schematic figures and the htmx rule partials, the
fabrication sheet model, staging cleanup, connection timeouts, and route
smoke tests. It also pins the write-safety behaviour of the guided tools: the
diameter clone replaces the target before inserting, find & replace commits once
or rolls back, detach and backup always close (and detach restores multi-user
mode). The fault-injection regressions cover mid-statement add-diameter failures
(bolt and anchor), drawing-style save/rule rollback, detach `MULTI_USER`
recovery, export copy/replacement failures that preserve the previous complete
pair, snapshot cleanup, staging-purge confirmation/CSRF and connection cleanup.
The interface is pinned too: the light/dark tokens and shared design
layer, the inline SVG icon set (no colour emoji, no CDN assets), and the
drawing-style editor's menu screens. Those database tests stub the
cursor and use temporary files, so they assert statement order,
commit/rollback calls, cleanup and route outcomes rather than live SQL Server
transaction or crash behaviour; live Advance Steel imports remain manual
(checklist in `docs/a6-manual-verification.md`):

```bash
pip install -r requirements-dev.txt   # adds pytest
python -m pytest tests/
```

The tree is also kept free of pyflakes findings; the same two commands run in
GitHub Actions (`.github/workflows/ci.yml`) on every push and pull request, so a
change that needs a database cannot silently break the suite:

```bash
pyflakes catalog_studio tests *.py
```

## Typical workflow

1. **Export or copy** the `.mdf` and `.ldf` pair: a catalog from Management Tools, or a style from the Drawing Style Manager. Never work on the live Advance Steel data directory.
2. **Upload** the pair in Catalog Studio.
3. **Attach** it to the disposable SQL Server using a clean database name. The type (bolt, anchor, shear stud, drawing style) is detected automatically. Attach only accepts a complete matching `.mdf` / `.ldf` pair currently present in the server-side staging folder: missing, stale, mismatched, symlinked, non-regular or path-escaping selections are rejected before any file copy or database operation.
4. **Inspect** the database: diameters and relationship warnings for catalogs, or the Drawing Style Editor and its integrity check for styles.
5. **Preview** a guided operation such as Add / Clone Diameter or Find & Replace, or make edits in the style editor.
6. **Apply** the change. Database changes run as transactions.
7. **Export a copy** (or **Detach & Export** when you are finished with the pair). "Export a copy" downloads the `<database>.mdf` and leaves the database attached, so the loop *export → import into Advance Steel → change something → export again* does not cost you a re-attach. Advance Steel rebuilds the log from the mdf, so the mdf alone is what to import; the matching `.ldf` is still written to `exports/` for the dashboard. The export also records Windows file paths, which Advance Steel requires (it refuses a database carrying Linux paths and reports it as "Source database is older than Release 5.1!"). It takes the database offline for the few milliseconds the copy takes and brings it back online; if the copy fails the database is still brought back and the previous exported pair is kept if replacement was interrupted.
8. **Test** it in a controlled Advance Steel environment before adopting it.

Before you export, `/compare` shows what actually changed between the original export and the edited copy: tables that appeared or disappeared, row-count deltas and the diameter keys on each side.

## Advance Steel round trip

Advance Steel Management Tools already provides the two ends of the workflow: export a complete component catalog, then import the repaired or extended catalog when the work is finished.

| Export the full bolt catalog | Import the finished bolt catalog |
| --- | --- |
| ![Export full bolt command in Advance Steel Management Tools](docs/images/advance-steel-export-bolts.png) | ![Import bolts command in Advance Steel Management Tools](docs/images/advance-steel-import-bolts.png) |

Catalog Studio operates on the `.mdf` / `.ldf` pair between those two steps. The original bolt definitions, grades, diameters, sets, holes, and automatic length rules remain visible in Advance Steel Management Tools:

![Advance Steel Management Tools bolt catalog editor](docs/images/advance-steel-management-tools-bolts.png)

Drawing styles follow the same pattern: export a style from the **Drawing Style Manager**, edit the pair in Catalog Studio, then import it back through the Drawing Style Manager. Rename the style in the editor first if you want a variant next to the original. Importing an edited style back into Advance Steel has not been tested yet (see [Safety and limitations](#safety-and-limitations)).

## What the web interface does

### Catalog dashboard (Fastener Management & Drawing Style Management)

The home page is split into two distinct workspaces (issue #20) above a shared ingest/export dock:

- **Fastener Management (`#fastenerManagementZone`)** — styled in an industrial cobalt/steel palette for `AstorBase` component catalogs (bolts, anchors, shear studs), listing attached fastener databases with direct launch buttons (`Bolt-Set Viewer`, `Anchor Configurator`, `Shear Stud Browser`, `Clone Diameter`, `Remove Diameter`, `Health`), a `Compare` shortcut, and new bolt/anchor catalog creation from scratch.
- **Drawing Style Management (`#drawingStyleManagementZone`)** — styled in a drafting-studio teal palette for Drawing Style Manager exports (`AstorDetails` / `AstorAddIn`), listing attached style databases with direct launch buttons (`Style Editor`, `Rename Deep Copies`, `Sub-style Usage`, `Health`) plus a dedicated card for **Detail Diff** (`/detail-diff`) and deep-copy prefix cleanup. Opening any drawing-style page (`drawing_style.html`, `drawing_style_rename.html`, `drawing_style_usage.html`, `detail_diff.html`, or `database.html` for a style export) shifts the workspace chrome (`body.cs-style-workspace`) to the same drafting-studio teal theme.
- **Shared Ingest, Staging & Export Dock**:
  - uploaded catalog pairs waiting to be attached;
  - per-pair **Remove** and **Clear staged uploads** actions with a staging
    trash (recoverable until an explicit purge) and confirmation counts/sizes;
  - completed exports ready for download, with a **Clear exports** action that
    moves them into `exports/.trash` (same recoverable-then-purge pattern) so the
    download list does not grow forever.

### Light and dark mode

A **Dark / Light** button in the navigation bar switches the interface theme. The choice is remembered in the browser (`localStorage`) and, on a first visit, follows the operating system's `prefers-color-scheme`; while no explicit choice has been made, a system change is followed live. Nothing is stored server-side.

The chrome re-themes: navigation, cards, tables, forms, alerts, badges and the drawing-style editor, including its helper panels and "changed cell" highlight. Engineering drawings deliberately stay on light "paper" in both themes - the Three.js schematic, the dimensioned bolt profile, the drawing-style schematic figures and label previews - because their strokes, dimension text and part colours are drawn for a light background. The printable fabrication sheet is always light.

Bootstrap 5.3.3's own `data-bs-theme` attribute drives the standard components; `static/css/theme.css` holds the colour tokens and the remaps for the light-only utility classes the templates use (`bg-white`, `bg-light`, `text-dark` inside `bg-light`). Bootstrap, htmx and Three.js are all vendored under `static/vendor/`, so the workbench runs with no network access, and the toolbar glyphs are inline SVG (`utils/icons.py`) rather than emoji, which render as tofu boxes on a host without a colour emoji font.

### Database overview

Opening an attached database shows every table and its live row count. Bolt and shear-stud catalogs also receive a diameter summary bar showing:

- nominal and internal millimetre values;
- related-record totals;
- orphan warnings for diameters with no working child records;
- shortcuts to the guided diameter tool and database-wide find/replace (shear-stud catalogs get the Shear Stud Browser and its transactional clone workflow instead).

Drawing-style databases show a **Drawing Style Editor** button instead of the diameter tools.

### Catalog health report

Every attached database has a **Health Report** page (`/db/<db>/health`). It aggregates the checks that already live in the per-type modules and groups the findings by area (catalog structure, diameters, hardware links, geometry, references), with an error / warning / note count and a row count for every table.

| Catalog type | What is checked |
| --- | --- |
| bolt | orphan diameters (no related rows at all) and diameters with no rows in one of the documented related tables (`SetBolts`, `SetOfBolts`, `SetNutsBolts`, `ScrewNew`, `BoltsDistances`) |
| anchor | names without any `AnchorsDefinition` length, definitions pointing at a missing anchor, hardware slots that resolve to no `SetNutsBolts` record (the configurator's own matcher), non-positive lengths/diameters and a thread longer than the rod |
| shear stud | the browser's completeness and naming findings, unchanged |
| drawing style | dangling in-file references from the style editor's integrity check, plus its structural notes |

The report is read-only: it never repairs anything, and every finding names the table it came from so it can be inspected in the raw table editor. A clean report is not a guarantee — it only means the checks this tool knows about did not fail. Existing samples show real findings (for example `Grade5` has a 10 mm diameter with no bolts and a 3/8" diameter with no nuts/washers).

The same findings download as `health.json` (the full report, including tables and sections) or `health.csv` (one row per finding: severity, area, code, table, message) from the **JSON** and **CSV** buttons on the page, for archiving a review or attaching to an issue.

### Comparing two catalogs

`/compare` (also a **Compare** button in the navigation bar) puts two attached databases side by side without changing either one:

- table presence — shared tables, tables only on one side;
- row counts per table with the delta between the two;
- diameter coverage for bolt, anchor and shear-stud catalogs: which keys exist on each side, their display names, related-row totals and orphan flags.

It answers "what changed between my original export and this repaired copy?" without detaching or re-importing anything. Only attached databases can be compared, and nothing is written.

### Detail diff (issue #15, Phase 1)

`/detail-diff` (the **Detail diff** button) compares two ASCII DXF exports of the same detail: one as the drawing style generated it, one after it was hand-edited. With the style export attached as well, it becomes the read-only half of the "learn the style from a hand edit" workflow:

- classifies every entity as Advance Steel or hand-made (AS layer prefix / AS XData, with the rule shown);
- reports what was added, removed, moved or changed, ignoring part marks, m-numbers and dimension values;
- describes a dimension chain by the feature it lands on, its direction (horizontal, along the main part, square to it), its side and its clearance from the existing chain;
- maps each edit to the style surface that owns it (dimension strategy, representation rules, label/title, scale) or explains why no style setting can make it (text height, colours, the AutoCAD dimension style);
- ranks existing dimension requests from the style and from the export's request library, lists reusable point rules, and flags a shared sub-style that other styles also use;
- detects a uniform size change and proposes the new `DetViewRequest.Scale`.

The page is read-only and parses both uploads in the request without storing them. The same POST returns the full report as JSON with `format=json` for an agent or an MCP server. Assumptions, the parser limits and the real-drawing verification procedure are in `docs/dxf-diff.md`; the apply path stays blocked until verification A4 passes and a real pair is checked under A7.

### Add / Clone and Remove Diameter wizards

These are the relationship-aware diameter operations in Catalog Studio.

**Add / Clone Diameter (`/db/<db>/add-diameter`)** lets you:

1. choose a standard imperial or metric target diameter;
2. select a known-working source diameter;
3. configure display-name replacement tokens;
4. choose which related tables to include;
5. optionally scale geometric values;
6. inspect table-by-table sample rows and counts;
7. apply the complete change atomically.

If any insert fails, the transaction rolls back rather than leaving half a diameter scattered through the catalog.

Re-applying the same target diameter is safe: the wizard replaces the existing target rows instead of duplicating them (bolt tables are cleared first, and on anchor catalogs the hole and length rows are removed before their parent anchor records). The preview shows how many existing rows will be replaced. Cloning a diameter onto itself is refused.

**Remove Diameter (`/db/<db>/remove-diameter`, issue #17)** is the companion operation for bolt and anchor catalogs:

- pick an existing diameter from the dropdown (or click `&times;` on any diameter badge on the database page);
- preview the exact row counts and sample rows that will be deleted across every related table (`SetBolts`, `SetNutsBolts`, `SetOfBolts`, `ScrewNew`, `BoltsDistances`, `BoltsDiameters` for bolts; `AnchorsHoleDefinition`, `AnchorsDefinition`, `AnchorsName`, `SetNutsBolts`, `BoltsDistances`, `BoltsDiameters` for anchors), with a warning when removing the last diameter in the catalog;
- take a fail-closed `COPY_ONLY` snapshot first, then cascade-delete in child-before-parent order inside one transaction.

### Pre-change snapshots

Before a batch write (diameter clone, diameter removal, deep-copy `RunName` rename, or find & replace) Catalog Studio takes a `COPY_ONLY` backup of the scratch database inside the container and copies it to `catalog_studio/snapshots/<database>/` next to a JSON manifest. If the snapshot cannot be taken, the write does not run.

The database page lists the snapshots for that database and offers **Prune older**, which keeps the newest N (default 5) and deletes the rest — an explicit action, never automatic, because a snapshot can be hundreds of megabytes.

Restoring is a deliberate manual step, because the in-container `.bak` is removed after the copy:

```bash
docker cp catalog_studio/snapshots/<database>/<file>.bak \
  hilti-scratch-sql:/var/opt/mssql/data/<file>.bak
```

then, from `sqlcmd` or SSMS inside the container:

```sql
ALTER DATABASE [<database>] SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
RESTORE DATABASE [<database>] FROM DISK = N'/var/opt/mssql/data/<file>.bak' WITH REPLACE;
ALTER DATABASE [<database>] SET MULTI_USER;
```

`snapshots.restore_plan()` produces exactly that command set for a chosen snapshot, and it is unit-tested, but the tool never runs it for you.

### Find & Replace

Searches textual columns across the database and reports matches by table and column before changing anything. This is useful when correcting catalog names, manufacturer designations, or legacy product labels. The whole replacement runs as one transaction, so a failure part-way through rolls back every column instead of leaving the catalog half changed; legacy `text`/`ntext` columns are converted on the fly because SQL Server's `REPLACE()` refuses them directly.

### Raw table editor

For work that does not fit a guided tool, each table can be browsed and filtered directly. Filters are limited to the table's own columns and to the equals / contains operators; anything else is rejected. Supported tables allow adding, editing, duplicating, and deleting rows.

Many Advance Steel tables use **composite primary keys** (`SetBolts`, `ScrewNew`, `SetNutsBolts`, `BoltsDistances`, and in style exports `DetObjReprMapItems (Key, Order)`). Rows are addressed by every key column together, and each edit/delete runs in a transaction that rolls back unless exactly one row is affected. Duplicating a composite-key row bumps the last integer key column (e.g. the next `Order` within the same `Key`).

Raw editing intentionally remains available, but relationship-dependent changes should use a guided workflow whenever possible.

### Bolt-set viewer (Phase 1 — read-only)

Bolt catalogs get a schematic Three.js visualizer that renders a selected bolt set as physical hardware: bolt head and shank, configured washers, nut, and the clamped-material grip zone. The page is built around three views of the same assembly:

- **3D schematic** — orbit/zoom, part labels on/off, perspective or orthographic, exploded slider, and click-a-part identification that highlights the matching row in the component table (and vice versa).
- **Dimensioned profile** — a flat elevation drawn from the same layout numbers: head, shank, hardware and clamped material in order, numbered balloons into a part legend, and dimensions (overall, shank under head, grip) in inches. It re-draws from the browser's preview edits, and it is the WebGL-free fallback.
- **Component table** — slot, role, side, stack order, catalogue match, and sizes.

All on-screen dimensions are shown in **inches** (the catalog stores millimetres internally, exactly as Advance Steel does). Component positions come from the catalog rows (see the verified/assumed mapping notes in `AGENTS.md`); anything unverified (the `Position`-sign side split, assumed hex heads, schematic thicknesses) stays labelled in the warnings/notes panels and in the profile footer. Nothing in the viewer writes to SQL — editing controls are a later phase.

The profile is redrawn from the browser's unsaved preview through `POST /db/<db>/bolt-set-viewer/sketch`, which re-renders the same server-side drawing from the posted layout (CSRF-checked, numbers clamped), so the 2D view and the 3D scene cannot drift apart.

### Assembly editor (Phase 2 — client-side preview)

The assembly editor at the bottom of the same page lets you experiment with a bolt set without touching the database: swap the component installed in each assembly position from the matching `SetNutsBolts` records, move components between the head side and the nut side, reorder the stack, and override the schematic clamped-material thickness. The preview re-lays out the hardware instantly and re-checks warnings (impossible stacks, missing records, grip limited by bolt length). These are local draft changes only. Handing them to a server-side preview/transaction flow (Phase 3) is parked with the rest of the write-back work; the `Position`-field semantics stay unverified.

### Anchor configurator (graphical)

Anchor catalogs get a matching schematic viewer: pick an anchor and a length variant (each `AnchorsDefinition` part), and Catalog Studio renders the rod, the thread zone, the concrete/surface plane, the nut-and-washer hardware (from `AnchorsName` → `SetNutsBolts`), and the bottom termination read from the records — plain rod, cast-in hex head, or a 90° L-hook (bend radius `HookRadius`, horizontal tail `DistanceA`). All dimensions are shown in inches; hover/click identifies each component's source record; assembled and exploded views plus a component table (the WebGL-free fallback) follow the bolt viewer's conventions. Field semantics that could not be verified offline (rod-length reference, concrete-plane placement, `Position` end grouping) are flagged as interpretation notes rather than silently assumed, exactly as with bolt `Position` values.

### Fabrication detail sheets (first vertical slice)

From the anchor configurator, any selection can open a **printable fabrication detail** (`Detail Sheet` button): a standalone, dimensioned SVG elevation (rod, thread zone, concrete plane, hardware with table references, hook/head termination) plus a fabrication-data table, hardware schedule, title block, provenance/audit block, and a prominent "NTS — USE WRITTEN DIMENSIONS" note. Dimensions come only from verified catalog fields — values that exist only as ambiguous columns are reported with their source labels and never drawn, and missing values never invent a number. Dimensions display in **imperial inches** (reduced 1/16-inch fractions with an `≈` marker for inexact conversions); metric/dual formatting helpers and their conversion tests remain for later phases. Paper sizes start with US Letter and 11 × 17 landscape. If validation finds a problem (missing/zero required fields, thread longer than the rod, no hook radius, unmatched hardware records) the sheet is watermarked **DRAFT / INCOMPLETE** and its suggested filename gains a `DRAFT_` prefix. PDF output currently uses the browser's Print / Save as PDF (vector, selectable text); server-side PDF generation and additional anchor shapes are later phases. The first supported family — `US_Hooked_Anchors` — and its exact field mapping are documented in `catalog_studio/utils/fabrication.py`.

### Drawing-style editor

Exports from the **Drawing Style Manager** (also `.mdf` / `.ldf`) are detected as `drawing style` and get a one-page editor at `/db/<db>/drawing-style` instead of the Style Manager's nested dialogs:

- **Menu screens** — a sticky menu lists the style, each view, its representation rules and its dimensions, then the shared libraries and the help page. One screen is shown at a time (the URL hash names it, prev/next walk the list), so a style with many views stays navigable instead of being one endless page.
- **Placement** — the style screen shows the view-arrangement strategy (spacing in ft-in, "arrange cuts in chains") and the style's placement switches; each view screen shows its arrangement direction and compass settings. The export stores those rules, not coordinates — Advance Steel computes the layout — so the page says so instead of drawing positions it cannot know, and numbers whose labels are not in the export are shown as `(AS enum)`.
- **Style identity** — picker name, help text, owner, title and cut-view title formulas with a live rendered preview.
- **Each view** — scale (shown as `1:16 (3/4" = 1'-0")`), representation map, dimension strategy, view-box depth, length clipping. Lengths display in feet-inches and accept either mm or ft-in (`2'-6 1/2"`).
- **Dimension setup** — every request row shows its point count and names, its axis and Above flag, and the file's own AS switches (global arrangement, grouping, combine, auto-separate, group number, label formula) as labelled badges with an "all fields" link.
- **In-place rule edits** — move / copy / delete / renumber swap only that view's rules block (htmx, vendored locally) instead of reloading the page, so a long style keeps its scroll position. The block is scoped to the view, so two views that share one representation map edit independently; saving fields posts in the background and reports through the page's flash area. Both paths still work without JavaScript, and the no-JS fallback returns to the rules screen of the view that sent the action.
- **Pictures of the numbers** — a style-level overview comparing how large each view prints, then per view a print-scale ruler, a view-box plan/section showing X/Y reach and front/behind depth, a length-clipping diagram naming each distance, and a dimension section with a "how to read a chain" explainer, a plan of every chain in the view (X chains above/below the part, Y chains beside it, numbered into a legend), and a chain sketch per request (collapsed behind a summary once a view has more than six). Each chain keeps one colour across the page: the number on its card is the colour of its lane in the plan and of its legend swatch, so the card and the picture are obviously the same chain. They redraw as you edit and each one states which readings are still unverified; they are schematics built from the row values, not Advance Steel's own output.
- **Representation rules** — a precedence ladder (first matching rule wins) above the editable rows, with dropdowns for object set, appearance, label strategy and linetype, the label each rule prints, and move up / move down / copy below / delete.
- **Libraries** — label formulas (live preview plus a click-to-insert token palette, with the token set and the `%%c` / `%%d` / `%%p` symbol escapes documented by Autodesk's style guide), label strategies, appearances with hatch swatches drawn at the preset's angle, object sets and their model roles. Long object-set member lists wrap inside a horizontally scrollable table, and the name field keeps a readable width. Each library is its own menu screen rather than a tab strip, so it is reachable directly by hash and never pushes the style content down the page.
- **Integrity check** — every in-file reference is checked before you export.
- **Rename Deep Copies (`/db/<db>/drawing-style/rename-copies`, issue #16)** — Advance Steel's **Deep copy** duplicates every sub-style level and prefixes `RunName` with `Copy of ` or `Copy (n) `. This tool scans all drawing-style `RunName` tables (`DetailStyle`, `DetViewRequest`, `DetViewDimStrategy`, `DetObjReprMap`, `DetObjQualifierSet`, `DetViewLabelStrategy`, `DetObjAppearance`), previews before/after names with optional strip, custom prefix/suffix, or find/replace, blocks same-table `RunName` collisions, takes a pre-change snapshot, and updates all selected rows in one transaction.
- **Sub-style usage** — a read-only "used by" page lists every drawing style that depends on a shared record (appearance, label formula, qualifier set, dimension setup) with the chain that connects them, plus the rows no style reaches.

![Drawing Style Editor: style identity, title formula preview, view settings](docs/images/drawing-style-editor.png)

![Representation rules grid with label previews](docs/images/drawing-style-rules.png)

Dropdowns come from the export's own `InfoTableRelations` table (Autodesk's column → lookup map) plus a few verified fixes. References to Autodesk's built-in databases aren't in the export, so those stay as raw numbers rather than guessed labels. Schema notes: [`docs/drawing-style-schema.md`](docs/drawing-style-schema.md).

Label formulas use Advance Steel's token syntax:

| Token | Meaning |
| --- | --- |
| `%Field` | model property, e.g. `%Position`, `%Name`, `%MainPartPosNum`, `%BoltCount`, `%Note`, `%Scale` |
| `#Newline` | line break |
| `#Height(mm)` | text height |
| `#Bold(0/1)`, `#Underline(0/1)`, `#Italic(0/1)`, `#Color(ACI)` | styling |
| `#Rounded`, `#Rectangle`, `#Frame`, `#Circle`, `#Box` … `#End` | framed text |

The preview fills fields with sample values (`%Position` → `b104`), so `#Rounded%Position#End#Newline#Height(3.20)%Name` previews as a framed mark over the part name.

To make a variant rather than overwrite a style, rename it before exporting. Unsaved edits are highlighted, and the save bar counts them; rule moves, copies and deletes apply immediately.

### Sub-style usage and orphan scan

The Style Manager hides a real hazard: appearances, label formulas, qualifier sets and dimension setups are shared library rows, and one edit changes every style that uses them. The export also renumbers all keys into one range (`22001`, `22002`, ...), so the links are invisible in the SQL tables.

`/db/<db>/drawing-style/usage` (button: **Sub-style usage**) answers both halves:

- **Referenced by** — pick a shared table and a record; the page lists every `DetailStyle` that reaches it through the containment chain (view request → representation map → rule → appearance/label strategy, or view request → dimension strategy → dimension item → point selection), with the picker name, owner and category numbers, and a hop-by-hop path. When more than one style depends on the record it says so up front.
- **Rows no drawing style reaches** — every row in the style tables that is unreachable from all `DetailStyle` rows, grouped by table with examples. In the checked-in samples this is a single unused grid-reference setting; it is a review prompt, not a delete list.

The chain is declared in `utils/style_usage.py` (`ASCENT_EDGES`) from the verified export shape, because the export's `InfoTableRelations` map states references but not which side contains which. Category values are Advance Steel built-in enums, shown as numbers because their labels are not in the export. Nothing is written, deduplicated, purged or compacted.

Autodesk's own Drawing Style Manager guide confirms the model and the two copy modes: **Copy** reuses the original sub-styles, **Deep copy** duplicates every level (prefixing each copy with `Copy of`). DSM's **Compact database** button already merges equal records and rewires references, so this page reports unreachable rows instead of duplicating that operation; run Compact in the Style Manager on a copy after reviewing the report.

### Shear-stud (connector) browser

Catalogs that carry the `Connector*` tables (currently the Nelson H4L exports) are detected as `shear stud` and get a browser at `/db/<db>/shear-stud-browser` with a preview-then-apply transactional clone workflow:

- **Families and lengths** — one card per family, one table per grade, one row per diameter with the authored `ConnectorDiameters.RunName`, the hole/spacing rule from `ConnectorDistances`, and every stud length as a chip (clicking one filters the stud table to that length).
- **Studs** — family, grade, diameter, length, display name, head diameter × height with round or n-sided head, weight and the raw `SetBolts.Type`, with a status column carrying the validation findings for each record.
- **Validation** — the documented minimum record set is checked per (family, grade, diameter): lookup rows, `ConnectorDiameters`, `ConnectorDistances`, `ConnectorRelations`, and at least one stud length. Orphan lookups, duplicate relations or stud rows, head diameter not larger than the shank, broken names and non-canonical diameter display strings are reported as error / warning / note rather than repaired.
- **Traceability** — every friendly value links back to its raw table, filtered to the matching record (for example `SetBolts` by diameter, or `ConnectorRelations` by connector diameter).
- **Units** — a `mm` / `inch` toggle switches every displayed dimension (diameters, lengths, hole rules, head geometry) without touching the stored millimetre values; inches reuse the fabrication-sheet convention (nearest 1/16 in, reduced fraction, `≈` when the millimetre value is not exactly representable). Filter links and the clone form carry the choice, while the clone proposal table keeps showing the values as they would be stored.
- **Clone proposal (preview only)** — a "Plan a clone" form takes a source family/grade/diameter plus a target diameter and free-form length list, then renders the INSERT-shaped rows it *would* need in `ConnectorDiameters`, `ConnectorDistances`, `ConnectorRelations` and `SetBolts`. Optionally it scales head geometry, weight and the hole rule by the diameter ratio and says so; blank along/across fields fall back to the (scaled) source rule. Duplicate diameters, lengths, names and relation keys, incomplete sources, non-numeric input and tight spacing are reported as issues that block the plan. The proposal is the review artifact; the separate **clone apply** action re-validates the same plan, takes a pre-change snapshot and inserts the rows in one transaction.

The browser and clone preview only read the catalog. Field meanings are **observed** from the exports; the diameter-clone round trip is verified (`A3.1`), and the only write path is the explicit **clone apply** action above (CSRF-checked, pre-change snapshot, one transaction). Delivered `Astor*` library copies stay read-only, so preview is available but apply is blocked. Schema notes: [`docs/shear-stud-schema.md`](docs/shear-stud-schema.md).

## Why bolt diameters are difficult

Advance Steel stores internal geometry in **millimetres**, even when the catalog displays imperial fractions.

| Nominal size | Stored value | Typical `RunName` |
| ---: | ---: | --- |
| 1/4 in | `6.35` | `' 1/4 inch'` |
| 3/8 in | `9.525` | `' 3/8 inch'` |
| 1/2 in | `12.7` | `' 1/2 inch'` |
| 5/8 in | `15.875` | `' 5/8 inch'` |
| 3/4 in | `19.05` | `' 3/4 inch'` |
| 7/8 in | `22.225` | `' 7/8 inch'` |
| 1 in | `25.4` | `' 1 inch'` |
| 1 1/4 in | `31.75` | `' 1 1/4 inch'` |
| 1 1/2 in | `38.1` | `' 1 1/2 inch'` |

The leading space in values such as `' 3/8 inch'` is deliberate and follows observed Advance Steel catalog formatting.

### The six-table bolt relationship

```mermaid
flowchart TD
    D["BoltsDiameters<br/>nominal size"]
    D --> BD["BoltsDistances<br/>hole and spacing rules"]
    D --> SN["ScrewNew<br/>grip and length rules"]
    D --> SO["SetOfBolts<br/>assembly recipes"]
    SO --> SB["SetBolts<br/>available bolt lengths"]
    SO --> NB["SetNutsBolts<br/>nuts and washers"]
```

| Table | Role in the catalog |
| --- | --- |
| `BoltsDiameters` | Available nominal diameters and Advance Steel display names |
| `BoltsDistances` | Hole tolerances plus along/across spacing values |
| `ScrewNew` | Grip bands and automatic bolt-length calculation rules |
| `SetOfBolts` | Assembly recipes connecting bolts, nuts, and washers |
| `SetNutsBolts` | Physical nut and washer records |
| `SetBolts` | Purchasable bolt lengths, head geometry, names, and weights |

A row added only to `BoltsDiameters` is therefore just a label. Without matching child records, it is not a functioning bolt family.

## Cloning and scaling

When cloning from a source diameter, Catalog Studio can calculate a diameter ratio:

```text
scale ratio = target diameter / source diameter
```

It can apply that ratio to selected linear dimensions and use the squared ratio for component weights. Name replacement is context-aware so changing a 1-inch diameter token does not also corrupt a 1 1/4-inch bolt length.

> [!IMPORTANT]
> Scaled geometry and weight are generated starting values, not certified product data. Validate head dimensions, nut and washer geometry, grip rules, weights, clearances, and spacing against the governing standard and manufacturer data before production use.

## Example repair result

The original development case repaired an `A325TC_mark` catalog by replacing an orphaned/miskeyed diameter with a complete 3/8-inch family:

- `BoltsDiameters`: one correct `9.525` mm entry;
- `BoltsDistances`: three tolerance rows;
- `ScrewNew`: three assembly calculation rows;
- `SetOfBolts`: three assembly definitions;
- `SetNutsBolts`: matching nut and washer components;
- `SetBolts`: 37 bolt lengths from 1 to 10 inches.

The joined export produced 1,071 bolt-assembly records with matching nut and washer data. That investigation became the basis of the cascading diameter engine.

## Command-line utilities

The repository also includes small inspection and export tools for development and diagnostics.

| Utility | Purpose |
| --- | --- |
| `db_inspect.py` | List tables, columns, row counts, and sample records |
| `inspect_schema.py` | Inspect the known anchor catalog schema |
| `diagnose_sets.py` | Inspect bolt assembly-set bindings |
| `export_bolts.py` | Export joined bolt and nut records to CSV |
| `export_catalog.py` | Export and normalise joined anchor catalog records |
| `explore_hilti.py` | Explore the attached Hilti catalog database |

Examples:

```bash
python db_inspect.py A325TC_mark
python export_bolts.py A325TC_mark output_catalog.csv
python export_catalog.py HiltiHY200 output_anchor_catalog.csv
```

## Project structure

```text
Advance_Catalog_Studio/
├── catalog_studio/
│   ├── app.py                 # Flask routes and application entry point
│   ├── config.py              # Local paths, SQL connection, and AS version
│   ├── templates/             # Browser interface
│   ├── static/
│   │   ├── js/bolt-set-viewer.js   # Three.js bolt-set visualizer + editor
│   │   ├── js/bolt-set-layout.js   # Client mirror of the bolt layout math
│   │   ├── js/anchor-configurator.js # Three.js anchor viewer
│   │   ├── js/theme.js            # Light/dark toggle (persistence, icons)
│   │   ├── css/theme.css          # Design tokens, tables, chips, Bootstrap remaps
│   │   ├── css/                   # bolt-set-viewer.css, fabrication-sheet.css
│   │   ├── img/                   # Brand mark + SVG favicon
│   │   └── vendor/
│   │       ├── bootstrap/          # Pinned local Bootstrap 5.3.3 (offline)
│   │       ├── three/              # Pinned local Three.js r160 (offline)
│   │       └── htmx/               # Pinned htmx 2.0.4 (offline partial updates)
│   └── utils/
│       ├── anchor_sets.py      # Anchor view model for the configurator
│       ├── icons.py            # Inline SVG icon set for the chrome
│       ├── bolt_sets.py        # Bolt-set view model for the viewer
│       ├── bolt_profile.py     # Dimensioned 2D assembly profile (SVG)
│       ├── fabrication.py      # Detail-sheet model: dims, validation, SVG
│       ├── drawing_styles.py   # Drawing-style tree, label parsing, relations
│       ├── style_diagrams.py   # Schematic SVG figures for drawing styles
│       ├── style_usage.py      # Reverse references (used-by) and orphan scan
│       ├── shear_studs.py      # Shear-stud (connector) browser model
│       ├── snapshots.py        # COPY_ONLY .bak snapshots, retention, restore plan
│       ├── compare.py          # Read-only comparison of two attached catalogs

│       ├── health.py          # Cross-type read-only health report
│       ├── db.py               # SQL inspection, composite-key-safe row ops, catalog operations
│       ├── docker_ops.py       # File transfer to/from scratch SQL Server
│       ├── metadata.py         # Atomic runtime metadata sidecar (git-ignored)
│       ├── schema_templates.py # New bolt and anchor database templates
│       ├── staging.py          # Upload/export file pairing
│       └── staging_cleanup.py  # Safe removal of staged uploads
├── tests/                     # Pytest: models, SVG figures, routes (no DB needed)
├── samples/                   # Example mdf/ldf catalog pairs (tracked)
├── .github/workflows/ci.yml   # Tests + lint on push/PR (no database needed)
├── docs/
│   ├── images/
│   ├── csrf-audit.md          # Every route: writes, CSRF handling, exemptions
│   ├── drawing-style-schema.md # Drawing Style Manager export investigation
│   └── shear-stud-schema.md   # Nelson H4L connector catalog investigation
├── db_inspect.py
├── diagnose_sets.py
├── export_bolts.py
├── export_catalog.py
└── inspect_schema.py
```

## Planned features

The long-term goal is to make catalog editing resemble the hardware being configured—not the SQL schema hiding underneath it. Writing to an Advance Steel database is off the current plan, so the work below is read-only unless explicitly noted.

### Graphical bolt-set builder

> Status: the read-only visualizer (Phase 1) and the client-side assembly editor (Phase 2) described in the sections above are implemented. Phase 3 (server-side preview and transaction) is **parked** with the write-back scope decision; verifying the `Position`-field semantics still improves the read-only viewer. The list below describes the longer-term idea, not scheduled work.

A visual assembly editor was planned for adjusting complete bolt sets without manually tracing `SetOfBolts`, `SetNutsBolts`, `SetBolts`, and `ScrewNew` records.

Longer-term capabilities include:

- an exploded bolt-stack view showing the bolt head, connected parts, nut, and each washer;
- clear control over component order, side, orientation, and assembly position;
- live grip-stack and available-length feedback;
- direct selection of bolt, nut, washer, grade, material, and set type;
- warnings for missing components, impossible combinations, and broken diameter links;
- a database-change preview before the adjusted set is committed.

The aim is simple: select and adjust the physical bolt assembly on screen, then let Catalog Studio maintain the related database records.

### Anchor configuration that makes sense

> Status: a graphical, read-only anchor viewer is implemented (see the Anchor configurator section above) and exercises the same rendering patterns as the bolt viewer. The purpose-built *editing* interface described below is parked with the write-back scope; it also depends on verifying the anchor `Position` semantics against a live catalog.

Anchor catalogs need a purpose-built interface rather than a generic form containing dozens of disconnected fields. The longer-term anchor configurator would organise data around the actual anchor and its installation geometry.

Such a configurator would include:

- a labelled anchor diagram with diameter, overall length, thread length, embedment, top distance, and other relevant dimensions;
- logical sections for anchor identity, material and strength, geometry, holes, nuts, washers, and installation rules;
- hardware-stack previews showing which nut and washer records are attached;
- guided configuration for supported anchor families instead of direct foreign-key entry;
- immediate relationship and completeness checks;
- a final "what Advance Steel will receive" preview before saving.

### Drawing styles

Next steps for the drawing-style editor. Writing back to Advance Steel is off the current plan, so the write items below are parked rather than scheduled:

- confirm that an edited style imports cleanly through the Drawing Style Manager, and how same-name styles are handled;
- clone a whole style inside one export, so several variants can ship in one file;
- edit arranger strategies with the same dropdowns (point selections are done; arranger editing is a write path and is parked);
- label the Advance Steel built-in values (geometric restrictions, object qualifiers, box modes) once they are verified against a live install;
- styles that use detail processes (`DetailProcess*` tables, empty in the first sample);
- selective deep-copy of a style branch: the guide confirms DSM's two modes (Copy shares sub-styles, Deep copy duplicates every level and prefixes each with `Copy of`), so a selective branch is a third mode whose keys and import behaviour still need a verified round trip;
- batch presentation replacement across styles: a write path that also needs the round trip, and it should reuse the sub-style usage report to warn about shared records;
- purging orphan rows: the tool reports unreachable rows but does not delete them, because a purged export has not been round-trip verified and the `.mdf` / `.ldf` pair must stay consistent for import;
- compaction: use the Drawing Style Manager's own **Compact database** function (it merges equal records and rewires references); Catalog Studio does not duplicate it.

### Catalog intelligence and comparison

Later releases may also add:

- a visual relationship map for any selected catalog component;
- full-catalog health checks and repair suggestions;
- side-by-side comparison of two catalog databases;
- reusable manufacturer/standard templates;
- change history, export reports, and reversible editing sessions;
- additional Advance Steel versions as their schema differences are verified.

These are planned features, not claims about the current release. Development will remain driven by verified Advance Steel behaviour and real catalog test cases.

## Safety and limitations

- Never point the tool at your live Advance Steel installation databases.
- Always retain the untouched source `.mdf` / `.ldf` pair.
- Test exported catalogs before rolling them into a working environment.
- SQL identifiers are handled separately from values through the shared `utils/sqlident.py` policy: database names stay strict (letters, digits, underscores), while catalog table/column identifiers may contain Advance Steel spaces and parentheses (such as `Number of Points` or `Diameter1 (mm)`) and are validated and bracket-quoted before execution. Metadata-derived names from attached catalogs are validated too.
- Only Advance Steel 2026 has been tested so far.
- Drawing-style round trips (edit → export → Drawing Style Manager import) have been verified at the SQL level only; test imports on a copy of your style library first.
- The Flask development server has no authentication or multi-user protections. Destructive cleanup actions require a CSRF token and are limited to files inside the runtime `catalog_studio/uploads/` staging area (removal moves files to `uploads/.trash`; attached databases, container files, exports, and the `samples/` examples are never touched).
- Catalog schemas can differ between Advance Steel versions and component families.
- The drawing-style usage page only reads. Purging orphan rows, deduplicating records with key remapping, cloning style branches and compacting/shrinking the database are **not** implemented: those write paths have not been round-trip verified, and deleting the `_log.ldf` would break the `.mdf` / `.ldf` pair Advance Steel imports.
- If detaching a database fails, Catalog Studio restores it to multi-user mode so it can still be reconnected. A database stuck in `RECOVERY_PENDING` ("Access is denied" on its files) can neither be detached nor brought online: restart the container, and if it survives that, `DROP DATABASE` it and re-attach from its own `.mdf` / `.ldf` copy. Each database now gets its own files (`<db>.mdf` / `<db>_log.ldf`), so two databases can no longer share one `mdf` — the cause of that state.
- Databases attached from a delivered Advance Steel library file (`AstorDetails.mdf`, `AstorBase.mdf`, `AstorAddIn.mdf`, `AstorSettings.mdf`) are recorded as such and kept **read-only**: every write route refuses them with an explanation. Attach a copy under a new database name to edit it.
- Catalog type/version and delivered-library provenance live in the runtime sidecar `catalog_studio/catalog_metadata.json` (git-ignored; written atomically). If the sidecar is missing, corrupt/unreadable, or has no entry for a database, every write route fails closed until the sidecar is restored or the catalog is reattached; reads, detach and export remain available. Ordinary catalogs omit the `library` flag, and reattaching/creating under a reused name clears any stale library entry. If metadata cannot be saved after SQL Server attaches a catalog, the attachment is rolled back (detached).
- Attaching validates the selected staged pair against the server-side staging inventory (plain basenames, matching MDF/LDF base, regular non-symlink files inside `catalog_studio/uploads/`) before copying files into SQL Server. Two attachments can still use the same staged pair under different database names.
- Every request that can change something (uploads, attach, create, detach, diameter clone/removal, find & replace, row CRUD, style edits, deep-copy rename, snapshot pruning) requires a session CSRF token; the central guard and the full route list are in `docs/csrf-audit.md`.
- Snapshot pruning is manual and keeps the newest five by default; restoring a snapshot is a documented `docker cp` + `RESTORE DATABASE ... WITH REPLACE` step, never automatic.
- Batch writes take a **pre-change snapshot** first: diameter clone, diameter removal, deep-copy `RunName` rename, and database-wide find & replace run `BACKUP DATABASE ... WITH COPY_ONLY` inside the scratch container and copy the `.bak` to `catalog_studio/snapshots/<database>/` with a JSON manifest. If the snapshot fails, the change is not attempted. Snapshots are runtime files and are git-ignored.

## Contributing

Catalog knowledge is the valuable bit. Bug reports, confirmed schema differences, reproducible catalog cases, and tested improvements are welcome through [GitHub Issues](https://github.com/meistro57/Advance_Catalog_Studio/issues); the navigation bar carries an **Issues** link to the same page so a problem can be filed straight from the tool.

When reporting a problem, include the Advance Steel version, catalog type, operation performed, expected result, and the relevant schema or error output. Do not attach customer data or live production databases.

## Licence and trademark notice

The source code is released under the [MIT License](LICENSE).

Advance Steel and Autodesk are trademarks of Autodesk, Inc. This is an independent community project and is not affiliated with or endorsed by Autodesk.
