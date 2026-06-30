"""Storage helpers for document import and placement."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "etc" / "config.yaml"

# Characters that are illegal or problematic in filesystem path components.
_PATH_SUBSTITUTIONS: list[tuple[str, str]] = [
    ("*", "_star"),
    ("?", "_qm"),
    ("<", "_lt"),
    (">", "_gt"),
    ("\"", "_dq"),
    ("|", "_pipe"),
    ("[", "_lsb"),
    ("]", "_rsb"),
    (":", "_col"),
]


def _sanitize_path_component(value: str) -> str:
    """Replace characters that are unsafe in filesystem path components."""
    for char, replacement in _PATH_SUBSTITUTIONS:
        value = value.replace(char, replacement)
    return value


def add_document_to_category(
	owner: str,
	superkey: str,
	key: str,
	source: str,
	name: str | None = None,
) -> dict[str, Any]:
	"""Copy a source document into the configured category directory."""

	paths = _load_paths()
	source_path = Path(source).expanduser().resolve()
	if not source_path.exists() or not source_path.is_file():
		raise FileNotFoundError(f"source file not found: {source_path}")

	target_dir = paths["data_root"] / _sanitize_path_component(owner) / _sanitize_path_component(superkey) / _sanitize_path_component(key)
	target_dir.mkdir(parents=True, exist_ok=True)

	target_name = name or source_path.name
	target_path = _unique_target_path(target_dir / target_name)
	shutil.copy2(source_path, target_path)

	result = {
		"owner": owner,
		"superkey": superkey,
		"key": key,
		"source": str(source_path),
		"target": str(target_path),
		"relative_target": str(target_path.relative_to(paths["data_root"])),
	}
	print(json.dumps(result, ensure_ascii=True))
	return result


def add_category(owner: str, superkey: str, key: str, fullname: str) -> dict[str, Any]:
	"""Append a category row to PSV and create category directories."""

	paths = _load_paths()
	owner = owner.strip()
	superkey = superkey.strip()
	key = key.strip()
	fullname = fullname.strip()

	if not owner or not key or not fullname:
		raise ValueError("owner, key, and fullname are required")

	rows = _read_psv_rows(paths["psv_path"])
	for row in rows:
		if row.get("owner", "") == owner and row.get("key", "") == key:
			raise ValueError(f"category already exists for owner={owner}, key={key}")

	_append_psv_row(paths["psv_path"], owner=owner, superkey=superkey, key=key, fullname=fullname)

	target_dir = paths["data_root"] / _sanitize_path_component(owner) / _sanitize_path_component(superkey) / _sanitize_path_component(key)
	target_dir.mkdir(parents=True, exist_ok=True)

	readme = target_dir / "README.md"
	if not readme.exists():
		readme.write_text(f"{fullname}\n", encoding="utf-8")

	result = {
		"owner": owner,
		"superkey": superkey,
		"key": key,
		"fullname": fullname,
		"psv_path": str(paths["psv_path"]),
		"category_path": str(target_dir),
	}
	print(json.dumps(result, ensure_ascii=True))
	return result


def _load_paths() -> dict[str, Path]:
	config: dict[str, Any] = {}
	if CONFIG_PATH.exists():
		with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
			config = yaml.safe_load(handle) or {}

	app_root = _resolve_config_root(config.get("APP_ROOTDIR"))
	onto_name = config.get("ONTO_NAME", "ontology-minimal2")

	data_candidates = [
		app_root / "var" / onto_name / "data",
		PROJECT_ROOT / "var" / onto_name / "data",
	]
	psv_candidates = [
		app_root / "etc" / onto_name / f"{onto_name}.psv",
		PROJECT_ROOT / "etc" / onto_name / f"{onto_name}.psv",
	]

	return {
		"project_root": PROJECT_ROOT,
		"data_root": _first_existing_path(data_candidates, data_candidates[0]),
		"psv_path": _first_existing_path(psv_candidates, psv_candidates[-1]),
	}


def _read_psv_rows(psv_path: Path) -> list[dict[str, str]]:
	if not psv_path.exists():
		return []

	with open(psv_path, newline="", encoding="utf-8") as handle:
		reader = csv.DictReader(
			filter(lambda row: row.strip() and not row.lstrip().startswith("#"), handle),
			delimiter="|",
		)
		rows: list[dict[str, str]] = []
		for row in reader:
			rows.append({
				(key or "").strip(): (value.strip() if isinstance(value, str) else "")
				for key, value in row.items()
			})
		return rows


def _append_psv_row(psv_path: Path, owner: str, superkey: str, key: str, fullname: str) -> None:
	psv_path.parent.mkdir(parents=True, exist_ok=True)
	if not psv_path.exists():
		with open(psv_path, "w", encoding="utf-8", newline="") as handle:
			handle.write("owner|superkey|key|fullname\n")

	with open(psv_path, "a", encoding="utf-8", newline="") as handle:
		handle.write(f"{owner}|{superkey}|{key}|{fullname}\n")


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


def _unique_target_path(target_path: Path) -> Path:
	if not target_path.exists():
		return target_path

	stem = target_path.stem
	suffix = target_path.suffix
	counter = 1
	while True:
		candidate = target_path.with_name(f"{stem}-{counter}{suffix}")
		if not candidate.exists():
			return candidate
		counter += 1
