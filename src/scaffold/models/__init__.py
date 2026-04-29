"""Data structures for learner, task, and session records."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

SCAFFOLD_LEVELS = ["none", "minimal", "partial", "full"]


def _first(data: Dict[str, Any], names: Iterable[str], default: Any = None) -> Any:
    for name in names:
        if name in data and data[name] not in (None, ""):
            return data[name]
    return default


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def to_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "success", "succeeded", "pass", "passed"}


def normalize_scaffold(value: Any) -> str:
    text = str(value or "none").strip().lower()
    aliases = {"zero": "none", "independent": "none", "checklist": "minimal", "hint": "partial", "hints": "partial", "modeling": "full", "step-by-step": "full"}
    text = aliases.get(text, text)
    return text if text in SCAFFOLD_LEVELS else "none"


def scaffold_index(level: str) -> int:
    return SCAFFOLD_LEVELS.index(normalize_scaffold(level))


def scaffold_from_index(index: int) -> str:
    return SCAFFOLD_LEVELS[max(0, min(index, len(SCAFFOLD_LEVELS) - 1))]


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    level: float
    confidence: float = 5.0
    category: str = "General"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Skill":
        identifier = str(_first(data, ["id", "skill_id", "name"], "skill")).strip()
        return cls(
            id=identifier,
            name=str(_first(data, ["name", "skill", "title"], identifier)).strip(),
            level=max(1.0, min(10.0, to_float(_first(data, ["level", "skill_level", "current_level", "user_level"], 1), 1))),
            confidence=max(1.0, min(10.0, to_float(_first(data, ["confidence", "confidence_level"], 5), 5))),
            category=str(_first(data, ["category", "domain"], "General")).strip() or "General",
        )


@dataclass(frozen=True)
class Task:
    id: str
    name: str
    skill_id: str
    difficulty: float
    support: str = "none"
    description: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        identifier = str(_first(data, ["id", "task_id", "name"], "task")).strip()
        return cls(
            id=identifier,
            name=str(_first(data, ["name", "task", "title"], identifier)).strip(),
            skill_id=str(_first(data, ["skill_id", "skill", "skill_name"], "")).strip(),
            difficulty=max(1.0, min(10.0, to_float(_first(data, ["difficulty", "task_level", "level"], 1), 1))),
            support=normalize_scaffold(_first(data, ["support", "scaffold", "scaffold_level"], "none")),
            description=str(_first(data, ["description", "notes"], "")).strip(),
        )


@dataclass(frozen=True)
class Session:
    skill_id: str
    task_id: str = ""
    success: bool = False
    scaffold: str = "none"
    confidence: Optional[float] = None
    stress: float = 0.0
    date: str = ""
    notes: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        date = str(_first(data, ["date", "timestamp", "when"], "")).strip()
        return cls(
            skill_id=str(_first(data, ["skill_id", "skill", "skill_name"], "")).strip(),
            task_id=str(_first(data, ["task_id", "task", "task_name"], "")).strip(),
            success=to_bool(_first(data, ["success", "succeeded", "result", "passed"], False)),
            scaffold=normalize_scaffold(_first(data, ["scaffold", "support", "scaffold_level"], "none")),
            confidence=None if _first(data, ["confidence", "confidence_after"], None) in (None, "") else to_float(_first(data, ["confidence", "confidence_after"], None)),
            stress=max(0.0, min(10.0, to_float(_first(data, ["stress", "difficulty_felt", "strain"], 0), 0))),
            date=date,
            notes=str(_first(data, ["notes", "reflection"], "")).strip(),
        )

    def sort_key(self) -> str:
        return self.date or "0000-00-00T00:00:00Z"


@dataclass
class Dataset:
    skills: List[Skill] = field(default_factory=list)
    tasks: List[Task] = field(default_factory=list)
    sessions: List[Session] = field(default_factory=list)
    source_files: List[str] = field(default_factory=list)

    def skill_map(self) -> Dict[str, Skill]:
        by_id = {s.id: s for s in self.skills}
        by_name = {s.name: s for s in self.skills}
        return {**by_name, **by_id}
