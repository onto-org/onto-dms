"""Simple web frontend for browsing ontology categories and documents."""

from __future__ import annotations

import base64
import csv
import io
import json
import logging
import mimetypes
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from email.parser import BytesParser
from email.policy import compat32
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "etc" / "config.yaml"
ODMS_SCRIPT = Path(__file__).resolve().with_name("odms.py")
STATIC_DIR = Path(__file__).resolve().with_name("static")

sys.path.insert(0, str(PROJECT_ROOT / "lib"))
from pathsanitize import sanitize_path_component as _sanitize_path_component  # noqa: E402

DEFAULT_HTML_PATH = STATIC_DIR / "index.html"


def _load_page_html() -> str:
    config: dict[str, Any] = {}
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}
    web_html = config.get("WEB_HTML")
    if web_html:
        html_path = Path(str(web_html)).expanduser()
        if not html_path.is_absolute():
            html_path = PROJECT_ROOT / html_path
    else:
        html_path = DEFAULT_HTML_PATH
    return html_path.read_text(encoding="utf-8")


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


# ---------------------------------------------------------------------------
# Payload cache — invalidated explicitly after every write operation
# ---------------------------------------------------------------------------
_payload_cache: dict[str, Any] | None = None


def _get_payload() -> dict[str, Any]:
    global _payload_cache
    if _payload_cache is None:
        _payload_cache = _build_payload()
    return _payload_cache


def _invalidate_payload_cache() -> None:
    global _payload_cache
    _payload_cache = None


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
                "path_hint": str(paths.data_root / _sanitize_path_component(owner)),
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
                "path_hint": str(paths.data_root / _sanitize_path_component(owner) / _sanitize_path_component(superkey) / _sanitize_path_component(key)),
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
        owner_root = data_root / _sanitize_path_component(owner_name)
        if not owner_root.exists():
            continue

        for category in categories.values():
            if category["owner"] != owner_name:
                continue

            category_path = data_root / _sanitize_path_component(owner_name) / _sanitize_path_component(category["superkey"]) / _sanitize_path_component(category["key"])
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
    relative_path = str(path.relative_to(data_root))
    token = _encode_path_token(relative_path)
    return {
        "id": f"document:{relative_path}",
        "type": "document",
        "name": path.name,
        "fullname": path.name,
        "description": f"Stored document in category {category['key']}.",
        "owner": category["owner"],
        "key": category["key"],
        "superkey": category["superkey"],
        "meta": {
            "token": token,
            "relative_path": relative_path,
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


def _find_document_by_token(payload: dict[str, Any], token: str) -> dict[str, Any] | None:
    stack = list(payload.get("owners", []))
    while stack:
        node = stack.pop()
        for document in node.get("documents", []):
            if document.get("meta", {}).get("token") == token:
                return document
        stack.extend(node.get("children", []))
    return None


class _MultipartField:
    """Minimal representation of a single uploaded file field."""

    def __init__(self, value: bytes, filename: str | None) -> None:
        self.file = io.BytesIO(value)
        self.filename = filename


class _MultipartForm:
    """Minimal multipart/form-data container (replaces removed cgi.FieldStorage)."""

    def __init__(self, fields: dict[str, list[tuple[bytes, str | None]]]) -> None:
        self._fields = fields

    def getfirst(self, name: str) -> str | None:
        items = self._fields.get(name)
        if not items:
            return None
        value, _ = items[0]
        return value.decode("utf-8", errors="replace")

    def __contains__(self, name: object) -> bool:
        return name in self._fields

    def __getitem__(self, name: str) -> _MultipartField:
        value, filename = self._fields[name][0]
        return _MultipartField(value, filename)


def _parse_multipart_form(headers: Any, fp: Any) -> _MultipartForm:
    """Parse a multipart/form-data request body without the removed cgi module."""
    content_type = headers.get("Content-Type", "")
    try:
        content_length = int(headers.get("Content-Length", 0) or 0)
    except ValueError:
        content_length = 0
    body = fp.read(content_length)
    msg = BytesParser(policy=compat32).parsebytes(
        b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body
    )
    fields: dict[str, list[tuple[bytes, str | None]]] = {}
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        cd = part.get("Content-Disposition", "")
        if not cd:
            continue
        cd_params: dict[str, str] = {}
        for segment in cd.split(";")[1:]:
            segment = segment.strip()
            if "=" in segment:
                k, v = segment.split("=", 1)
                cd_params[k.strip().lower()] = v.strip().strip('"')
        name = cd_params.get("name", "")
        filename = cd_params.get("filename")
        payload = part.get_payload(decode=True) or b""
        if name:
            fields.setdefault(name, []).append((payload, filename))
    return _MultipartForm(fields)


def _encode_path_token(relative_path: str) -> str:
    return base64.urlsafe_b64encode(relative_path.encode("utf-8")).decode("ascii").rstrip("=")


def _decode_path_token(token: str, data_root: Path) -> Path:
    padding = "=" * (-len(token) % 4)
    relative_path = base64.urlsafe_b64decode((token + padding).encode("ascii")).decode("utf-8")
    candidate = (data_root / relative_path).resolve()
    data_root_resolved = data_root.resolve()
    candidate.relative_to(data_root_resolved)
    return candidate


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


def _invoke_store_add_document(owner: str, superkey: str, key: str, source_path: Path, name: str) -> dict[str, Any]:
    command = [
        sys.executable,
        str(ODMS_SCRIPT),
        "store",
        "add-document",
        "--owner",
        owner,
        "--superkey",
        superkey,
        "--key",
        key,
        "--source",
        str(source_path),
        "--name",
        name,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "document import failed").strip())

    try:
        return json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("document import returned invalid metadata") from exc


def _invoke_store_add_category(owner: str, superkey: str, key: str, fullname: str) -> dict[str, Any]:
    command = [
        sys.executable,
        str(ODMS_SCRIPT),
        "store",
        "add-category",
        "--owner",
        owner,
        "--superkey",
        superkey,
        "--key",
        key,
        "--fullname",
        fullname,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "category creation failed").strip())

    try:
        return json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("category creation returned invalid metadata") from exc


def _invoke_store_delete_category(owner: str, superkey: str, key: str) -> dict[str, Any]:
    command = [
        sys.executable,
        str(ODMS_SCRIPT),
        "store",
        "delete-category",
        "--owner",
        owner,
        "--superkey",
        superkey,
        "--key",
        key,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "category deletion failed").strip())
    try:
        return json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("category deletion returned invalid metadata") from exc


class OntologyRequestHandler(BaseHTTPRequestHandler):
    """Serve the ontology browser UI and JSON payload."""

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/" or parsed.path.startswith("/documents/") and not parsed.path.startswith("/documents/content/"):
            self._send_html(_load_page_html())
            return
        if parsed.path == "/api/tree":
            self._send_json(_get_payload())
            return
        if parsed.path.startswith("/api/documents/"):
            token = parsed.path.removeprefix("/api/documents/")
            self._handle_document_meta(token)
            return
        if parsed.path.startswith("/documents/content/"):
            token = parsed.path.removeprefix("/documents/content/")
            self._handle_document_content(token, parse_qs(parsed.query))
            return
        if parsed.path == "/health":
            self._send_json({"status": "ok"})
            return
        if parsed.path.startswith("/static/"):
            self._handle_static(parsed.path.removeprefix("/static/"))
            return
        self.send_error(404, "Not Found")

    def do_POST(self):
      parsed = urlparse(self.path)
      if parsed.path == "/documents/upload":
        self._handle_document_upload()
        return
      if parsed.path == "/categories/create":
        self._handle_category_create()
        return
      if parsed.path == "/categories/delete":
        self._handle_category_delete()
        return
      self.send_error(404, "Not Found")

    def log_message(self, fmt: str, *args: Any) -> None:
        pass

    def _handle_document_meta(self, token: str) -> None:
        payload = _get_payload()
        document = _find_document_by_token(payload, token)
        if not document:
            self.send_error(404, "Document not found")
            return
        self._send_json(document)

    def _handle_document_content(self, token: str, query: dict[str, list[str]]) -> None:
        paths = _load_paths()
        try:
            document_path = _decode_path_token(token, paths.data_root)
        except Exception:
            self.send_error(400, "Invalid document token")
            return

        if not document_path.exists() or not document_path.is_file():
            self.send_error(404, "Document not found")
            return

        mime_type, _ = mimetypes.guess_type(document_path.name)
        content_type = mime_type or "application/octet-stream"
        payload = document_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        disposition = "attachment" if query.get("download") else "inline"
        self.send_header("Content-Disposition", f'{disposition}; filename="{document_path.name}"')
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _handle_document_upload(self) -> None:
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self._send_json({"error": "multipart/form-data is required"}, status=400)
            return

        form = _parse_multipart_form(self.headers, self.rfile)

        owner = (form.getfirst("owner") or "").strip()
        superkey = (form.getfirst("superkey") or "").strip()
        key = (form.getfirst("key") or "").strip()
        upload_field = form["document"] if "document" in form else None
        if not owner or not key or upload_field is None or not getattr(upload_field, "file", None):
            self._send_json({"error": "owner, key, and document are required"}, status=400)
            return

        file_name = Path(upload_field.filename or "document.bin").name
        temp_path = None
        try:
            suffix = Path(file_name).suffix
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
                temp_path = Path(handle.name)
                handle.write(upload_field.file.read())

            result = _invoke_store_add_document(owner, superkey, key, temp_path, file_name)
            _invalidate_payload_cache()
            payload = _get_payload()
            document = _find_document_by_token(payload, _encode_path_token(result["relative_target"]))
            self._send_json({
                "status": "ok",
                "category": {
                    "owner": owner,
                    "superkey": superkey,
                    "key": key,
                },
                "document": document,
            })
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    def _handle_category_create(self) -> None:
        data = self._read_json_body()
        owner = str(data.get("owner", "")).strip()
        superkey = str(data.get("superkey", "")).strip()
        key = str(data.get("key", "")).strip()
        fullname = str(data.get("fullname", "")).strip()

        if not owner or not key or not fullname:
            self._send_json({"error": "owner, key, and fullname are required"}, status=400)
            return

        try:
            _invoke_store_add_category(owner, superkey, key, fullname)
            _invalidate_payload_cache()
            self._send_json({
                "status": "ok",
                "category": {
                    "owner": owner,
                    "superkey": superkey,
                    "key": key,
                    "fullname": fullname,
                },
            })
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _handle_category_delete(self) -> None:
        data = self._read_json_body()
        owner = str(data.get("owner", "")).strip()
        superkey = str(data.get("superkey", "")).strip()
        key = str(data.get("key", "")).strip()

        if not owner or not key:
            self._send_json({"error": "owner and key are required"}, status=400)
            return

        try:
            _invoke_store_delete_category(owner, superkey, key)
            _invalidate_payload_cache()
            self._send_json({
                "status": "ok",
                "category": {"owner": owner, "superkey": superkey, "key": key},
            })
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _read_json_body(self) -> dict[str, Any]:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return {}
        if content_length <= 0:
            return {}

        raw = self.rfile.read(content_length)
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _handle_static(self, filename: str) -> None:
        # Prevent path traversal: only allow simple filenames (no slashes/dots leading)
        if "/" in filename or "\\" in filename or filename.startswith("."):
            self.send_error(400, "Bad Request")
            return
        file_path = STATIC_DIR / filename
        if not file_path.exists() or not file_path.is_file():
            self.send_error(404, "Not Found")
            return
        mime_type, _ = mimetypes.guess_type(filename)
        content_type = mime_type or "application/octet-stream"
        payload = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        self.wfile.write(payload)

    def _send_html(self, body: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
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
