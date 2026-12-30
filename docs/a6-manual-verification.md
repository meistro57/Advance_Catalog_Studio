# A6 manual verification — Advance Steel 2026 MDF/LDF export-import

The automated SQL Server 2019 portion is complete (see
`docs/verification-log.md` A6.11): the exported pair is complete, version 904,
carries Windows paths, reattaches cleanly with matching data, and leaves the
source files unchanged. **A SQL Server attach is not proof that Advance Steel
imports the files.** This checklist covers the remaining live Advance Steel
2026 step. Record the result as a new `docs/verification-log.md` entry
(A6.12) and leave issue #30 open until it passes.

**Guardrails:** use only an expendable scratch catalog copy on a controlled
Advance Steel 2026 install. Never operate on a live production catalog or live
Advance Steel data directory. Keep the `.mdf` and `_log.ldf` from the *same*
export together; never mix halves from different attempts. Keep an untouched
backup of the original pair.

## Checklist

1. **Record the baseline.** Note the date, operator, Advance Steel 2026 build
   (`Help` → `About`), and the source catalog name. Confirm the scratch SQL
   Server 2019 container (`mcr.microsoft.com/mssql/server:2019-latest`) is
   running and `db.server_file_version()` reports `904`.

2. **Hash the source pair.** Hash both source files before uploading, for
   example in Git Bash/WSL:
   ```bash
   sha256sum samples/A325TC.mdf samples/A325TC_log.ldf
   ```
   Copy the pair into `catalog_studio/uploads/` (or use another expendable
   scratch pair) and attach it in Catalog Studio under a fresh unique database
   name. Record the name; do not reuse a name from an earlier import attempt.

3. **Make one controlled edit.** Change something unmistakable in the scratch
   database (for example, edit one `BoltsDiameters.RunName` value to add a
   short marker such as `A6-VERIFY`, or add one clone diameter). Record the
   old and new value and where it should appear in Advance Steel.

4. **Export the pair.** Click **Detach & Export** (or **Export a copy**; for
   A6 prefer Detach & Export) and wait for success. In
   `catalog_studio/exports/` confirm **both** files exist and are non-empty:
   `<name>.mdf` and `<name>_log.ldf` (sizes in bytes, not 0). If you
   downloaded files from the dashboard, download both halves from the same
   export. Re-run the step 2 hashes; the source files must be byte-identical.

5. **Prepare the Advance Steel machine.**
   - **Back up** `C:\ProgramData\Autodesk\Advance Steel 2026\<language>\ASSettings_User.xml`
     (for example the `USA` folder) to `ASSettings_User.xml.bak`. If Advance
     Steel or Management Tools has hung or crashed, or reports settings/database
     errors *before* the import, close Advance Steel, rename
     `ASSettings_User.xml` to `ASSettings_User.xml.old`, and restart Advance
     Steel so it recreates default settings. This is a user-settings cache, not
     catalog data; Catalog Studio never writes it.
   - Close Advance Steel and Management Tools. In the folder where you will
     place the test pair, delete any **temporary files left by an earlier import
     attempt** (Autodesk KB lists these leftovers as a cause of *"Source
     database is older than Release 5.1!"*). Do not delete your kept source
     pair.
   - Copy the matched `<name>.mdf` and `<name>_log.ldf` pair into a clean,
     empty test folder on Windows (for example `C:\AS-A6-Test\`). Keep both
     files beside each other.

6. **Import in Advance Steel 2026.**
   - Start Advance Steel 2026 and wait until it fully loads.
   - For a component catalog, open **Management Tools** and use its import
     command (the Bolt Catalog import button shown in the README screenshot;
     use the matching command for an anchor or shear-stud catalog). Select
     `<name>.mdf` from the test folder.
   - For a drawing style, open **Drawing Style Manager** → **Import Drawing
     Styles** and select `<name>.mdf`.
   - Expected: the import completes with no error dialog. In particular there
     must be no *"Source database is older than Release 5.1!"* message and no
     log-file error, and the existing catalog/style stays usable.

7. **Verify the result in Advance Steel.** Confirm the edited marker/value from
   step 3 appears in the catalog/style UI (for a drawing style, the imported
   style appears in the list; for a component catalog, the edited display name
   or new diameter is visible and usable). Close and reopen Advance Steel if
   needed and confirm it persists. Note any errors or warnings exactly.

8. **If the historical symptoms appear, record and recover.**
   - **"Source database is older than Release 5.1!"** — confirm the exported
     file is version 904 with Windows recorded paths (A6.11 already verifies
     this for exports), delete only AS-created temporary files from the test
     folder, retry from a fresh copy of the original export pair under a new
     database name, and never edit live Advance Steel databases. Record the
     exact message and what changed the outcome.
   - **Log-file complaint** — confirm the `_log.ldf` beside the `.mdf` is the
     one from the same export, close any process holding the files, and do not
     substitute a log from another attempt. Advance Steel rebuilds a log from
     the mdf if needed (A6.6), but keep the matched pair together.
   - **Hang / Management Tools will not open** — close Advance Steel, restore
     or rename `ASSettings_User.xml`, restart, and retry. Record whether that
     recovered the session.

9. **Record the evidence.** Add `A6.12` to `docs/verification-log.md` with the
   date/operator, Advance Steel build, source catalog and SHA-256 values,
   imported file names, exact steps, expected vs observed result, any error
   messages or screenshots/log paths, and verdict (`pass`, `fail`, or
   `inconclusive`). Only after an observed successful Advance Steel import may
   `TODO.md` A6 be marked done and issue #30 closed.
