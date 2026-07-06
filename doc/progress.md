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

## 2026-06-29 / 2026-06-30

### HTML Extraction

- Extracted the inline `PAGE_HTML` string from `bin/web.py` into a dedicated file `bin/static/index.html`.
- Replaced the module-level constant with `_load_page_html()`, which reads the file from disk on each request.
- Added `WEB_HTML` config key to `etc/config.yaml` (commented out by default); set it to any absolute or project-relative path to use a custom HTML file instead of the built-in one.

### Bug Fix: owners/categories NameError

- Fixed a `NameError` in `_build_payload()`: `owners` and `categories` dicts were used but never initialized as local variables (leftover from a previous global-state approach).
- Added `owners: dict[str, dict[str, Any]] = {}` and `categories: dict[tuple[str, str], dict[str, Any]] = {}` at the top of the function body.

### Category Creation — Supercategory Select

- Replaced the static `data-superkey` attribute on the category create form with a `<select name="superkey">` dropdown.
- The dropdown is populated at render time from `state.lookup`, listing all existing categories for the same owner, sorted by key.
- The option matching the currently viewed node is pre-selected; a "— root (no parent) —" option is always present as the first choice.
- Updated `bindCategoryForms()` to read `superkey` from the select element instead of `form.dataset.superkey`.

### Ontology Data Fixes

- Changed `A7.1` superkey from `A.*` to `A7` so it nests correctly under A7 in the tree.
- Removed stale test entry `JK||test|test` from `ontology-minimal2.psv`.

### Supercategory Select — General Category Options

- Extended the supercategory `<select>` in the category create form with a second group of options: "general categories".
- A general category key is derived by taking the first letter of each existing category key for the same owner and appending `.*` (e.g. all `A`-prefixed categories yield `A.*`).
- Unique general-category options are sorted and inserted between "— root (no parent) —" and the specific category options.
- This matches the PSV convention where top-level groups use `A.*` as their superkey.

### Filesystem Path Sanitization

- Characters that are illegal or problematic in filesystem path components (`* ? < > " | [ ] :`) are now substituted before any on-disk operation; the logical key (e.g. `A.*`) is preserved unchanged in the PSV and in the UI.
- Substitution table and logic extracted into a dedicated shared module `lib/pathsanitize.py` (`sanitize_path_component()`).
- `lib/` is added to `sys.path` at import time in `bin/store.py`, `bin/web.py`, `bin/onto.py`, and `bin/odms.py`; each imports `sanitize_path_component` from `pathsanitize` rather than maintaining a local copy.
- Sanitization is applied at every filesystem path construction site: `store.add_document_to_category`, `store.add_category`, `onto.onto_init` directory creation, `web._build_payload` path hints, and `web._attach_documents` category path resolution.
- CLI entry points in `odms.py` sanitize argument values before forwarding to store functions, giving the same behavior as the web frontend.

### Delete Empty Category Feature

- **`bin/store.py`** — `delete_category(owner, superkey, key)`:
  - Scans the category directory with `rglob`; raises `ValueError` listing the document count if any non-`README.md` files are found.
  - Rewrites the PSV file without the deleted row via `_rewrite_psv()`.
  - Removes the category directory tree with `shutil.rmtree`.
- **`bin/odms.py`** — new `store delete-category` subcommand (`--owner`, `--superkey`, `--key`).
- **`bin/web.py`** — `POST /categories/delete` route, `_handle_category_delete()` handler, and `_invoke_store_delete_category()` subprocess helper.
- **`bin/static/index.html`** — a "Delete category" card is rendered for every `category` node:
  - On success: tree reloads, selection moves to the parent owner node.
  - On failure (non-empty): the server error message is displayed in the card as a large red error via the existing `.error` CSS class; the button is re-enabled so the user can act on the message without losing context.