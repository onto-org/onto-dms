# onto-dms Progress

This file is intended to be maintained as a running engineering log. Append new work,
validation results, blockers, and decisions here as implementation continues.

## 2026-06-25

### Recent Past

- Reviewed the current Python codebase for runtime and packaging issues.
- Identified a broken console-script entry in `pyproject.toml`: the configured `dms.cli.main:app` target does not exist in the repository.
- Identified a CLI dispatch bug in `bin/odms.py`: `web start` passed argparse args into `web_start`, but the handler previously accepted no arguments.
- Identified path-handling risks in `bin/onto.py`: config and output paths depend on a hard-coded external root path from `etc/config.yaml`.
- Identified silent filesystem failure handling in `bin/onto.py`: directory creation exceptions were swallowed without surfacing actionable errors.

### Current Session Progress

- Implemented a working web frontend in `bin/web.py` using Python's built-in HTTP server.
- Added a browser UI that:
  - renders the ontology tree grouped by owner and category,
  - overlays discovered documents from the generated data folders,
  - shows owner attributes and category metadata,
  - shows document metadata including relative path, MIME type, size, and timestamps,
  - supports simple client-side filtering in the tree view.
- Added a JSON API endpoint at `/api/tree` and a health endpoint at `/health`.
- Updated `bin/odms.py` so CLI handlers are dispatched through dedicated command functions.
- Fixed `web start` CLI handling and added `--host` and `--port` arguments.
- Changed ontology initialization import behavior so ontology config is loaded only for ontology commands, not for starting the web app.
- Updated `README.md` usage examples for ontology initialization and web startup.

### Current Behavior

- `python bin/odms.py web start --host 127.0.0.1 --port 8000` should start the web app once a real Python interpreter is available.
- The web app resolves the ontology PSV file from configured paths when possible and otherwise falls back to workspace-local defaults.
- The web app tolerates a missing `var/` data tree and still renders the ontology/category structure from the PSV file.

### Validation Status

- Editor diagnostics report no errors in the touched files:
  - `bin/odms.py`
  - `bin/web.py`
- Runtime validation is currently blocked in this shell because `python.exe` resolves to the zero-byte Microsoft Store alias at `C:/Users/jkellerm/AppData/Local/Microsoft/WindowsApps/python.exe` instead of a real interpreter.

### Next Useful Steps

- Run a live smoke test against the web server once a real Python interpreter path is available.
- Decide whether to fix the packaging entry point in `pyproject.toml` so the repo exposes a valid installed CLI command.
- Optionally add document open/download links and a richer category detail view in the web UI.

### Log Updates

- Confirmed that progress tracking should continue in this markdown file instead of being treated as a one-off snapshot.
- Retained the current runtime blocker note: the active shell still resolves `python.exe` to the Windows Store alias stub rather than a usable interpreter.
- Future changes should be appended here with the date, touched areas, validation outcome, and unresolved issues.

### Additional Web Work

- Added a CLI-backed document import flow instead of introducing a separate API server component.
- Added `store add-document` to `bin/odms.py` and implemented file placement logic in `bin/store.py`.
- Extended `bin/web.py` to support category-level uploads from the browser using multipart form submission handled by the existing web server.
- The web server now persists uploaded files by invoking the CLI command with `sys.executable` and the existing `bin/odms.py` entrypoint.
- Added document details routes and a dedicated document-details page.
- Added an inline viewer for images, PDFs, and text-like formats, with download fallback for other file types.
- Static validation after these edits reports no editor errors in `bin/odms.py`, `bin/store.py`, or `bin/web.py`.

### Category Creation Feature

- Added CLI command `store add-category` in `bin/odms.py`.
- Implemented category persistence in `bin/store.py`:
  - appends new category rows to the ontology PSV,
  - creates corresponding category directories,
  - creates a category README when missing,
  - prevents duplicate `(owner, key)` categories.
- Added web UI category creation forms in `bin/web.py` for owner and category detail pages.
- Added web route `POST /categories/create` that invokes the CLI `store add-category` command and refreshes the tree client-side.
- Editor diagnostics after the feature show no errors in touched files (`bin/odms.py`, `bin/store.py`, `bin/web.py`).