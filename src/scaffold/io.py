"""Input loading for SCaffold JSON and CSV files."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .models import Dataset, Session, Skill, Task

KIND_ALIASES = {
    "skills": "skills", "skill": "skills", "learners": "skills", "learner": "skills",
    "tasks": "tasks", "task": "tasks", "sessions": "sessions", "session": "sessions", "practice": "sessions",
}


def _records_from_json(value: Any) -> Dict[str, List[Dict[str, Any]]]:
    out = {"skills": [], "tasks": [], "sessions": []}
    if isinstance(value, list):
        # A list file must be named by kind; caller handles this path.
        out["records"] = [x for x in value if isinstance(x, dict)]
        return out
    if not isinstance(value, dict):
        return out
    for key, records in value.items():
        kind = KIND_ALIASES.get(str(key).lower())
        if kind and isinstance(records, list):
            out[kind].extend(x for x in records if isinstance(x, dict))
    return out


def _read_json(path: Path) -> Dict[str, List[Dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    parsed = _records_from_json(data)
    if "records" in parsed:
        kind = _kind_from_name(path)
        return {"skills": [], "tasks": [], "sessions": [], kind: parsed["records"]}
    return parsed


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _kind_from_name(path: Path) -> str:
    name = path.stem.lower()
    for token, kind in KIND_ALIASES.items():
        if token in name:
            return kind
    raise ValueError(f"Cannot infer data kind from {path.name}; use skills/tasks/sessions in the filename")


def discover_files(input_dir: Path) -> List[Path]:
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")
    if input_dir.is_file():
        return [input_dir]
    return sorted([p for p in input_dir.iterdir() if p.suffix.lower() in {".json", ".csv"}])


def load_dataset(input_dir: str | Path) -> Dataset:
    root = Path(input_dir)
    dataset = Dataset()
    for path in discover_files(root):
        suffix = path.suffix.lower()
        if suffix == ".json":
            grouped = _read_json(path)
            for record in grouped.get("skills", []):
                dataset.skills.append(Skill.from_dict(record))
            for record in grouped.get("tasks", []):
                dataset.tasks.append(Task.from_dict(record))
            for record in grouped.get("sessions", []):
                dataset.sessions.append(Session.from_dict(record))
        elif suffix == ".csv":
            kind = _kind_from_name(path)
            records = _read_csv(path)
            if kind == "skills":
                dataset.skills.extend(Skill.from_dict(r) for r in records)
            elif kind == "tasks":
                dataset.tasks.extend(Task.from_dict(r) for r in records)
            elif kind == "sessions":
                dataset.sessions.extend(Session.from_dict(r) for r in records)
        dataset.source_files.append(str(path))
    if not dataset.skills:
        raise ValueError(f"No skills found in {root}. Add skills.json/csv or scaffold.json with a skills array.")
    return dataset
