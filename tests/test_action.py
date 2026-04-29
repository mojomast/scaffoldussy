import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scaffold.analysis import analyze, classify_zpd, independent_success_streak, trend_for_skill
from scaffold.io import load_dataset
from scaffold.models import Dataset, Session, Skill, Task, normalize_scaffold, scaffold_from_index, scaffold_index
from scaffold.report import render_markdown

ROOT = Path(__file__).resolve().parents[1]
ACTION_YML = ROOT / "action.yml"


def sample_dataset():
    skill = Skill(id="knife", name="Knife skills", level=4, confidence=6)
    tasks = [
        Task(id="easy", name="Slice banana", skill_id="knife", difficulty=1, support="none"),
        Task(id="zpd", name="Dice onion", skill_id="knife", difficulty=5, support="none"),
        Task(id="hard", name="Tourne potatoes", skill_id="knife", difficulty=8, support="none"),
    ]
    sessions = [Session(skill_id="knife", task_id="zpd", success=True, scaffold="partial", date="2026-01-01")]
    return Dataset([skill], tasks, sessions)


def test_action_yml_exists():
    assert ACTION_YML.exists()


def test_action_yml_is_valid_yaml():
    data = yaml.safe_load(ACTION_YML.read_text())
    assert data["runs"]["using"] == "composite"
    assert "SCaffold" in data["name"]


def test_action_has_description():
    data = yaml.safe_load(ACTION_YML.read_text())
    assert data.get("description")


def test_action_maps_inputs_to_cli_flags():
    text = ACTION_YML.read_text()
    assert "--input-dir" in text
    assert "--output" in text
    assert "--fade-after" in text
    assert "scaffold" in text


def test_normalize_scaffold_aliases():
    assert normalize_scaffold("independent") == "none"
    assert normalize_scaffold("checklist") == "minimal"
    assert normalize_scaffold("hints") == "partial"
    assert normalize_scaffold("modeling") == "full"


def test_scaffold_index_roundtrip():
    assert scaffold_from_index(scaffold_index("partial")) == "partial"
    assert scaffold_from_index(99) == "full"
    assert scaffold_from_index(-3) == "none"


def test_skill_from_dict_clamps_level():
    skill = Skill.from_dict({"id": "x", "level": "99", "confidence": "0"})
    assert skill.level == 10
    assert skill.confidence == 1


def test_task_from_dict_support_alias():
    task = Task.from_dict({"id": "t", "skill_id": "x", "difficulty": "4", "support": "hints"})
    assert task.support == "partial"
    assert task.difficulty == 4


def test_session_from_dict_boolean_result():
    session = Session.from_dict({"skill_id": "x", "result": "passed", "scaffold": "checklist"})
    assert session.success is True
    assert session.scaffold == "minimal"


def test_classify_too_easy():
    fit = classify_zpd(Skill("s", "Skill", 6), Task("t", "Task", "s", 3))
    assert fit.classification == "too_easy"


def test_classify_zpd():
    fit = classify_zpd(Skill("s", "Skill", 4), Task("t", "Task", "s", 5))
    assert fit.classification == "zpd"
    assert fit.score >= 80


def test_classify_too_hard():
    fit = classify_zpd(Skill("s", "Skill", 2), Task("t", "Task", "s", 6))
    assert fit.classification == "too_hard"


def test_support_raises_effective_level():
    unsupported = classify_zpd(Skill("s", "Skill", 4), Task("t", "Task", "s", 6, "none"))
    supported = classify_zpd(Skill("s", "Skill", 4), Task("t", "Task", "s", 6, "full"))
    assert supported.gap < unsupported.gap


def test_trend_no_history():
    trend = trend_for_skill(Skill("s", "Skill", 3), [])
    assert trend.status == "no_history"


def test_trend_struggling_after_two_failures():
    sessions = [Session("s", success=False), Session("s", success=False)]
    trend = trend_for_skill(Skill("s", "Skill", 3), sessions)
    assert trend.status == "struggling"


def test_trend_consolidation_after_successes():
    sessions = [Session("s", success=True), Session("s", success=True), Session("s", success=True)]
    trend = trend_for_skill(Skill("s", "Skill", 3), sessions)
    assert trend.status == "consolidation"


def test_independent_mastery_threshold():
    sessions = [Session("s", success=True, scaffold="none") for _ in range(10)]
    trend = trend_for_skill(Skill("s", "Skill", 3), sessions)
    assert trend.status == "independent_mastery"
    assert independent_success_streak(sessions) == 10


def test_analyze_generates_fits_advice_and_plan():
    result = analyze(sample_dataset())
    assert len(result.fits) == 3
    assert len(result.advice) == 3
    assert result.plan
    assert any(f.classification == "zpd" for f in result.plan)


def test_recommendation_re_scaffolds_hard_task():
    result = analyze(sample_dataset())
    hard = next(a for a in result.advice if a.task.id == "hard")
    assert hard.re_scaffold is True
    assert hard.recommended_support in {"minimal", "partial", "full"}


def test_recommendation_fades_after_successes():
    ds = Dataset(
        [Skill("s", "Skill", 4)],
        [Task("t", "Task", "s", 5, "partial")],
        [Session("s", success=True), Session("s", success=True), Session("s", success=True)],
    )
    result = analyze(ds, fade_after=3)
    assert result.advice[0].fade is True
    assert result.advice[0].recommended_support == "minimal"


def test_load_combined_json(tmp_path):
    (tmp_path / "scaffold.json").write_text(json.dumps({
        "skills": [{"id": "s", "name": "Skill", "level": 3}],
        "tasks": [{"id": "t", "skill_id": "s", "difficulty": 4}],
        "sessions": [{"skill_id": "s", "success": True}],
    }))
    ds = load_dataset(tmp_path)
    assert len(ds.skills) == len(ds.tasks) == len(ds.sessions) == 1


def test_load_split_csv(tmp_path):
    (tmp_path / "skills.csv").write_text("id,name,level\ns,Skill,3\n")
    (tmp_path / "tasks.csv").write_text("id,name,skill_id,difficulty\nt,Task,s,4\n")
    (tmp_path / "sessions.csv").write_text("skill_id,success,scaffold\ns,true,none\n")
    ds = load_dataset(tmp_path)
    assert ds.skills[0].id == "s"
    assert ds.tasks[0].skill_id == "s"
    assert ds.sessions[0].success is True


def test_load_requires_skills(tmp_path):
    with pytest.raises(ValueError):
        load_dataset(tmp_path)


def test_report_contains_required_sections():
    report = render_markdown(analyze(sample_dataset()))
    assert "# SCaffold ZPD Report" in report
    assert "## ZPD Fit Scores" in report
    assert "## Practice Plan" in report
    assert "Regression and Internalization" in report


def test_unknown_task_skill_warning():
    ds = Dataset([Skill("s", "Skill", 2)], [Task("t", "Task", "missing", 3)], [])
    result = analyze(ds)
    assert result.warnings


def test_cli_help_runs():
    proc = subprocess.run([sys.executable, "-m", "scaffold", "--help"], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, text=True, capture_output=True)
    assert proc.returncode == 0
    assert "--input-dir" in proc.stdout


def test_cli_smoke_writes_report(tmp_path):
    data = tmp_path / ".scaffold"
    data.mkdir()
    (data / "scaffold.json").write_text(json.dumps({
        "skills": [{"id": "s", "name": "Skill", "level": 3}],
        "tasks": [{"id": "t", "name": "Task", "skill_id": "s", "difficulty": 4, "support": "minimal"}],
        "sessions": [{"skill_id": "s", "task_id": "t", "success": True, "scaffold": "minimal", "date": "2026-01-01"}],
    }))
    out = tmp_path / "report.md"
    proc = subprocess.run([sys.executable, "-m", "scaffold", "--input-dir", str(data), "--output", str(out)], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, text=True, capture_output=True)
    assert proc.returncode == 0, proc.stderr
    assert out.exists()
    assert "Task" in out.read_text()
