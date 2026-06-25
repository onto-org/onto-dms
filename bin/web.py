"""Simple web frontend for browsing ontology categories and documents."""

from __future__ import annotations

import csv
import json
import logging
import mimetypes
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "etc" / "config.yaml"

PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>onto-dms</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f4efe8;
      --panel: rgba(255, 252, 248, 0.92);
      --panel-strong: #fffaf4;
      --text: #1f1b17;
      --muted: #6a5f54;
      --accent: #0d6b5f;
      --accent-soft: #dcefe9;
      --line: rgba(65, 54, 44, 0.12);
      --shadow: 0 18px 60px rgba(58, 37, 12, 0.12);
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(13, 107, 95, 0.12), transparent 34%),
        radial-gradient(circle at bottom right, rgba(151, 87, 44, 0.16), transparent 28%),
        linear-gradient(180deg, #f9f4ee 0%, var(--bg) 100%);
    }

    .shell {
      display: grid;
      grid-template-columns: minmax(320px, 420px) minmax(420px, 1fr);
      gap: 24px;
      padding: 24px;
    }

    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 24px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(12px);
    }

    .sidebar {
      padding: 20px;
      position: sticky;
      top: 24px;
      max-height: calc(100vh - 48px);
      overflow: auto;
    }

    .content {
      padding: 28px;
      min-height: calc(100vh - 48px);
    }

    .eyebrow {
      margin: 0 0 8px;
      font-size: 0.78rem;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--accent);
    }

    h1 {
      margin: 0;
      font-size: clamp(2rem, 4vw, 3.4rem);
      line-height: 0.95;
      font-weight: 700;
    }

    .subtitle {
      margin: 16px 0 24px;
      color: var(--muted);
      max-width: 48rem;
      line-height: 1.5;
    }

    .summary-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 24px;
    }

    .summary-card {
      background: var(--panel-strong);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 16px;
    }

    .summary-card strong {
      display: block;
      font-size: 1.75rem;
      margin-bottom: 4px;
    }

    .tree-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
    }

    .tree-toolbar input {
      width: 100%;
      padding: 12px 14px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: #fff;
      font: inherit;
    }

    #tree {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    details {
      border: 1px solid var(--line);
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.7);
      overflow: hidden;
    }

    summary {
      list-style: none;
      cursor: pointer;
      padding: 12px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    summary::-webkit-details-marker { display: none; }

    .summary-main {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }

    .summary-title {
      font-size: 0.98rem;
      font-weight: 700;
    }

    .summary-subtitle {
      color: var(--muted);
      font-size: 0.84rem;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 999px;
      padding: 0.26rem 0.6rem;
      background: var(--accent-soft);
      color: var(--accent);
      font-size: 0.78rem;
      font-weight: 700;
      white-space: nowrap;
    }

    .branch {
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding: 0 10px 12px 18px;
    }

    .node-button {
      width: 100%;
      text-align: left;
      border: 1px solid transparent;
      background: transparent;
      border-radius: 14px;
      padding: 10px 12px;
      color: inherit;
      font: inherit;
      cursor: pointer;
    }

    .node-button:hover,
    .node-button.is-active {
      border-color: var(--line);
      background: rgba(13, 107, 95, 0.07);
    }

    .node-title {
      display: block;
      font-weight: 700;
      margin-bottom: 2px;
    }

    .node-subtitle {
      display: block;
      color: var(--muted);
      font-size: 0.82rem;
    }

    .detail-card {
      background: var(--panel-strong);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 22px;
      margin-bottom: 18px;
    }

    .detail-card h2,
    .detail-card h3 {
      margin-top: 0;
    }

    .meta-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }

    .meta-item {
      padding: 12px 14px;
      border-radius: 16px;
      background: #fff;
      border: 1px solid var(--line);
    }

    .meta-item span {
      display: block;
      color: var(--muted);
      font-size: 0.76rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 6px;
    }

    .doc-list {
      display: grid;
      gap: 12px;
    }

    .doc-row {
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px 16px;
      background: #fff;
    }

    .doc-row strong {
      display: block;
      margin-bottom: 8px;
    }

    .empty-state {
      padding: 28px;
      border: 1px dashed var(--line);
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.55);
      color: var(--muted);
    }

    @media (max-width: 980px) {
      .shell {
        grid-template-columns: 1fr;
      }

      .sidebar {
        position: static;
        max-height: none;
      }

      .summary-grid,
      .meta-grid {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
  <div class="shell">
    <aside class="panel sidebar">
      <div class="tree-toolbar">
        <input id="tree-filter" type="search" placeholder="Filter owners, categories, documents">
      </div>
      <div id="tree"></div>
    </aside>
    <main class="panel content">
      <p class="eyebrow">Ontology Document Browser</p>
      <h1 id="title">onto-dms</h1>
      <p id="subtitle" class="subtitle"></p>
      <section id="summary" class="summary-grid"></section>
      <section id="details"></section>
    </main>
  </div>
  <script>
    const state = {
      payload: null,
      selectedId: null,
      lookup: new Map(),
      activeButton: null,
    };

    async function bootstrap() {
      const response = await fetch('/api/tree');
      if (!response.ok) {
        throw new Error('Failed to load ontology tree');
      }
      state.payload = await response.json();
      indexNodes(state.payload.owners || []);
      renderShell();
      renderTree();
      const firstOwner = (state.payload.owners || [])[0];
      if (firstOwner) {
        selectNode(firstOwner.id);
      } else {
        renderDetails(null);
      }
    }

    function indexNodes(nodes) {
      nodes.forEach((node) => {
        state.lookup.set(node.id, node);
        indexNodes(node.children || []);
      });
    }

    function renderShell() {
      const payload = state.payload;
      document.getElementById('title').textContent = payload.title;
      document.getElementById('subtitle').textContent = payload.description;
      document.getElementById('summary').innerHTML = [
        summaryCard(payload.summary.owners, 'Owners'),
        summaryCard(payload.summary.categories, 'Categories'),
        summaryCard(payload.summary.documents, 'Documents'),
      ].join('');
    }

    function summaryCard(value, label) {
      return `<article class="summary-card"><strong>${value}</strong><span>${label}</span></article>`;
    }

    function renderTree() {
      const filterValue = document.getElementById('tree-filter').value.trim().toLowerCase();
      const tree = document.getElementById('tree');
      const owners = (state.payload.owners || [])
        .map((owner) => renderNode(owner, filterValue))
        .filter(Boolean);
      tree.innerHTML = owners.length ? owners.join('') : '<div class="empty-state">No matching owners, categories, or documents.</div>';
      bindNodeButtons();
    }

    function renderNode(node, filterValue) {
      const haystack = [
        node.name,
        node.fullname,
        node.owner,
        node.superkey,
        ...(node.documents || []).map((doc) => `${doc.name} ${doc.relative_path}`),
      ].join(' ').toLowerCase();
      const childHtml = (node.children || [])
        .map((child) => renderNode(child, filterValue))
        .filter(Boolean)
        .join('');
      const matches = !filterValue || haystack.includes(filterValue) || childHtml;
      if (!matches) {
        return '';
      }

      const documents = (node.documents || []).map((documentNode) => {
        const label = documentNode.meta.mime_type || 'document';
        return `
          <button class="node-button" data-node-id="${documentNode.id}">
            <span class="node-title">${escapeHtml(documentNode.name)}</span>
            <span class="node-subtitle">${escapeHtml(label)} · ${escapeHtml(documentNode.meta.relative_path)}</span>
          </button>
        `;
      }).join('');

      const branch = childHtml || documents ? `<div class="branch">${childHtml}${documents}</div>` : '';
      const subtitle = node.type === 'owner'
        ? `${node.meta.document_count} documents`
        : `${node.owner || 'Unassigned'} · ${node.meta.document_count} documents`;
      return `
        <details open>
          <summary>
            <div class="summary-main">
              <span class="summary-title">${escapeHtml(node.name)}</span>
              <span class="summary-subtitle">${escapeHtml(subtitle)}</span>
            </div>
            <span class="badge">${node.type}</span>
          </summary>
          <div class="branch">
            <button class="node-button" data-node-id="${node.id}">
              <span class="node-title">${escapeHtml(node.fullname || node.name)}</span>
              <span class="node-subtitle">${escapeHtml(node.meta.path_hint || 'Ontology node')}</span>
            </button>
            ${branch}
          </div>
        </details>
      `;
    }

    function bindNodeButtons() {
      document.querySelectorAll('.node-button').forEach((button) => {
        if (button.dataset.bound === '1') {
          return;
        }
        button.dataset.bound = '1';
        button.addEventListener('click', () => selectNode(button.dataset.nodeId, button));
      });
    }

    function selectNode(nodeId, button) {
      state.selectedId = nodeId;
      if (state.activeButton) {
        state.activeButton.classList.remove('is-active');
      }
      state.activeButton = button || document.querySelector(`[data-node-id="${nodeId}"]`);
      if (state.activeButton) {
        state.activeButton.classList.add('is-active');
      }
      renderDetails(state.lookup.get(nodeId));
    }

    function renderDetails(node) {
      const details = document.getElementById('details');
      if (!node) {
        details.innerHTML = '<div class="empty-state">No ontology data found yet. Initialize the ontology or add documents into the generated category folders.</div>';
        return;
      }

      const metaEntries = Object.entries(node.meta || {})
        .filter(([, value]) => value !== null && value !== '' && value !== undefined)
        .map(([key, value]) => `<div class="meta-item"><span>${escapeHtml(key.replace(/_/g, ' '))}</span>${escapeHtml(String(value))}</div>`)
        .join('');

      const ownerEntries = [
        metaPair('Owner', node.owner || 'n/a'),
        metaPair('Key', node.key || 'n/a'),
        metaPair('Parent', node.superkey || 'root'),
        metaPair('Type', node.type),
      ].join('');

      const documents = (node.documents || []).length
        ? `<div class="detail-card"><h3>Documents</h3><div class="doc-list">${node.documents.map(renderDocumentRow).join('')}</div></div>`
        : '<div class="detail-card"><h3>Documents</h3><div class="empty-state">No documents stored in this category yet.</div></div>';

      details.innerHTML = `
        <div class="detail-card">
          <p class="eyebrow">${escapeHtml(node.type)}</p>
          <h2>${escapeHtml(node.fullname || node.name)}</h2>
          <p class="subtitle">${escapeHtml(node.description || node.meta.path_hint || 'Ontology node metadata')}</p>
          <div class="meta-grid">${ownerEntries}</div>
        </div>
        <div class="detail-card">
          <h3>Metadata</h3>
          <div class="meta-grid">${metaEntries || '<div class="empty-state">No metadata available.</div>'}</div>
        </div>
        ${documents}
      `;
    }

    function renderDocumentRow(doc) {
      const meta = doc.meta || {};
      const pairs = [
        ['Relative path', meta.relative_path],
        ['Size', meta.size_display],
        ['MIME type', meta.mime_type],
        ['Modified', meta.modified_at],
        ['Created', meta.created_at],
        ['Accessed', meta.accessed_at],
      ].filter(([, value]) => value)
       .map(([label, value]) => metaPair(label, value))
       .join('');
      return `<article class="doc-row"><strong>${escapeHtml(doc.name)}</strong><div class="meta-grid">${pairs}</div></article>`;
    }

    function metaPair(label, value) {
      return `<div class="meta-item"><span>${escapeHtml(label)}</span>${escapeHtml(String(value))}</div>`;
    }

    function escapeHtml(value) {
      return value
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#39;');
    }

    document.getElementById('tree-filter').addEventListener('input', renderTree);

    bootstrap().catch((error) => {
      document.getElementById('details').innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
    });
  </script>
</body>
</html>
"""


@dataclass
class AppPaths:
    """Resolved filesystem locations used by the web app."""

    project_root: Path
    app_root: Path
    psv_path: Path
    data_root: Path
    config: dict[str, Any]


def _load_paths() -> AppPaths:
    config: dict[str, Any] = {}
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}

    app_root = _resolve_config_root(config.get("APP_ROOTDIR"))
    onto_name = config.get("ONTO_NAME", "ontology-minimal2")

    psv_candidates = [
        app_root / "etc" / onto_name / f"{onto_name}.psv",
        PROJECT_ROOT / "etc" / onto_name / f"{onto_name}.psv",
        PROJECT_ROOT / "etc" / "ontology-minimal2" / "ontology-minimal2.psv",
    ]
    data_candidates = [
        app_root / "var" / onto_name / "data",
        PROJECT_ROOT / "var" / onto_name / "data",
    ]

    return AppPaths(
        project_root=PROJECT_ROOT,
        app_root=app_root,
        psv_path=_first_existing_path(psv_candidates, psv_candidates[-1]),
        data_root=_first_existing_path(data_candidates, data_candidates[0]),
        config=config,
    )


def _resolve_config_root(config_root: Any) -> Path:
    if not config_root:
        return PROJECT_ROOT

    candidate = Path(str(config_root)).expanduser()
    if not candidate.is_absolute():
        candidate = (PROJECT_ROOT / candidate).resolve()
    return candidate if candidate.exists() else PROJECT_ROOT


def _first_existing_path(candidates: list[Path], fallback: Path) -> Path:
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return fallback


def _read_rows(psv_path: Path) -> list[dict[str, str]]:
    if not psv_path.exists():
        return []

    with open(psv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(
            filter(lambda row: row.strip() and not row.lstrip().startswith("#"), handle),
            delimiter="|",
        )
        rows = []
        for row in reader:
            rows.append({
                (key or "").strip(): (value.strip() if isinstance(value, str) else "")
                for key, value in row.items()
            })
        return rows


def _build_payload() -> dict[str, Any]:
    paths = _load_paths()
    rows = _read_rows(paths.psv_path)
    owners: dict[str, dict[str, Any]] = {}
    categories: dict[tuple[str, str], dict[str, Any]] = {}

    for row in rows:
        owner = row.get("owner", "") or "Unassigned"
        key = row.get("key", "")
        superkey = row.get("superkey", "")
        fullname = row.get("fullname", "") or key or owner

        owner_node = owners.setdefault(owner, {
            "id": f"owner:{owner}",
            "type": "owner",
            "name": owner,
            "fullname": f"Owner {owner}",
            "description": f"Categories and documents assigned to owner {owner}.",
            "owner": owner,
            "key": owner,
            "superkey": "",
            "meta": {
                "document_count": 0,
                "category_count": 0,
                "path_hint": str(paths.data_root / owner),
            },
            "children": [],
            "documents": [],
        })

        category_node = {
            "id": f"category:{owner}:{key}",
            "type": "category",
            "name": key,
            "fullname": fullname,
            "description": fullname,
            "owner": owner,
            "key": key,
            "superkey": superkey,
            "meta": {
                "owner": owner,
                "superkey": superkey or "root",
                "document_count": 0,
                "path_hint": str(paths.data_root / owner / superkey / key),
            },
            "children": [],
            "documents": [],
        }
        categories[(owner, key)] = category_node
        owner_node["meta"]["category_count"] += 1

    for (owner, key), category in categories.items():
        parent_key = category.get("superkey", "")
        parent_category = categories.get((owner, parent_key))
        if parent_category:
            parent_category["children"].append(category)
        else:
            owners[owner]["children"].append(category)

    _attach_documents(paths.data_root, owners, categories)
    _sort_tree(list(owners.values()))

    document_count = sum(owner["meta"]["document_count"] for owner in owners.values())
    title_name = paths.config.get("ONTO_NAME", "onto-dms")
    title_domain = paths.config.get("ONTO_DOMAIN", "")
    return {
        "title": title_name,
        "description": (
            f"Browse ontology categories, owners, and stored documents"
            + (f" for {title_domain}." if title_domain else ".")
        ),
        "summary": {
            "owners": len(owners),
            "categories": len(categories),
            "documents": document_count,
        },
        "owners": list(owners.values()),
        "paths": {
            "psv_path": str(paths.psv_path),
            "data_root": str(paths.data_root),
        },
    }


def _attach_documents(
    data_root: Path,
    owners: dict[str, dict[str, Any]],
    categories: dict[tuple[str, str], dict[str, Any]],
) -> None:
    if not data_root.exists():
        return

    for owner_name, owner_node in owners.items():
        owner_root = data_root / owner_name
        if not owner_root.exists():
            continue

        for category in categories.values():
            if category["owner"] != owner_name:
                continue

            category_path = data_root / owner_name / category["superkey"] / category["key"]
            if not category_path.exists():
                continue

            documents = []
            for path in sorted(category_path.rglob("*")):
                if not path.is_file() or path.name == "README.md":
                    continue
                documents.append(_document_node(path, data_root, category))

            category["documents"] = documents
            category["meta"]["document_count"] = len(documents)
            owner_node["meta"]["document_count"] += len(documents)


def _document_node(path: Path, data_root: Path, category: dict[str, Any]) -> dict[str, Any]:
    stat = path.stat()
    mime_type, _ = mimetypes.guess_type(path.name)
    return {
        "id": f"document:{path.as_posix()}",
        "type": "document",
        "name": path.name,
        "fullname": path.name,
        "description": f"Stored document in category {category['key']}.",
        "owner": category["owner"],
        "key": category["key"],
        "superkey": category["superkey"],
        "meta": {
            "relative_path": str(path.relative_to(data_root)),
            "absolute_path": str(path),
            "size_bytes": stat.st_size,
            "size_display": _format_size(stat.st_size),
            "mime_type": mime_type or "application/octet-stream",
            "created_at": _iso_timestamp(stat.st_ctime),
            "modified_at": _iso_timestamp(stat.st_mtime),
            "accessed_at": _iso_timestamp(stat.st_atime),
        },
        "children": [],
        "documents": [],
    }


def _sort_tree(nodes: list[dict[str, Any]]) -> None:
    nodes.sort(key=lambda node: (node["name"], node["fullname"]))
    for node in nodes:
        node["children"].sort(key=lambda child: (child["name"], child["fullname"]))
        node["documents"].sort(key=lambda document: document["name"])
        _sort_tree(node["children"])


def _iso_timestamp(value: float) -> str:
    return datetime.fromtimestamp(value).isoformat(sep=" ", timespec="seconds")


def _format_size(size: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{size} B"


class OntologyRequestHandler(BaseHTTPRequestHandler):
    """Serve the ontology browser UI and JSON payload."""

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(PAGE_HTML)
            return
        if parsed.path == "/api/tree":
            self._send_json(_build_payload())
            return
        if parsed.path == "/health":
            self._send_json({"status": "ok"})
            return
        self.send_error(404, "Not Found")

    def log_message(self, fmt: str, *args: Any) -> None:
        # logging.info("web %s - %s", self.address_string(), fmt %% args)
        pass

    def _send_html(self, body: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def web_start(args=None):
    """Start the ontology browser web server."""

    host = getattr(args, "host", "127.0.0.1")
    port = getattr(args, "port", 8000)

    server = ThreadingHTTPServer((host, port), OntologyRequestHandler)
    logging.info("Serving ontology browser on http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info("Stopping ontology browser")
    finally:
        server.server_close()
