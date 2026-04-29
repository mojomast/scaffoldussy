"""ZPD scoring, scaffolding recommendations, tracking, and planning."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .models import Dataset, Session, Skill, Task, scaffold_from_index, scaffold_index


@dataclass(frozen=True)
class ZPDFit:
    task: Task
    skill: Skill
    effective_level: float
    gap: float
    classification: str
    score: int
    reason: str


@dataclass(frozen=True)
class SupportAdvice:
    task: Task
    current_support: str
    recommended_support: str
    actions: List[str]
    fade: bool = False
    re_scaffold: bool = False


@dataclass(frozen=True)
class SkillTrend:
    skill: Skill
    status: str
    consecutive_successes: int
    consecutive_failures: int
    independent_successes: int
    success_rate: float
    evidence: str


@dataclass
class AnalysisResult:
    dataset: Dataset
    fits: List[ZPDFit] = field(default_factory=list)
    advice: List[SupportAdvice] = field(default_factory=list)
    trends: List[SkillTrend] = field(default_factory=list)
    plan: List[ZPDFit] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def adjusted_level(skill: Skill, support: str = "none") -> float:
    # Support extends potential performance; full modeling can bridge more than a checklist.
    return min(10.0, skill.level + {"none": 0.0, "minimal": 0.5, "partial": 1.0, "full": 1.5}.get(support, 0.0))


def classify_zpd(skill: Skill, task: Task) -> ZPDFit:
    effective = adjusted_level(skill, task.support)
    gap = task.difficulty - effective
    if gap <= -2:
        classification = "too_easy"
        score = max(0, int(55 + gap * 10))
        reason = "task is well below the learner's actual/potential level"
    elif -1 <= gap <= 1:
        classification = "zpd"
        score = int(100 - abs(gap) * 15)
        reason = "task sits near the edge of current ability"
    elif gap >= 2:
        classification = "too_hard"
        score = max(0, int(55 - (gap - 2) * 10))
        reason = "task is beyond the current scaffolded reach"
    else:
        # Transition bands (-2,-1) and (1,2) still count as near-ZPD but less ideal.
        classification = "zpd"
        score = 72
        reason = "task is close to the ZPD boundary"
    return ZPDFit(task=task, skill=skill, effective_level=effective, gap=round(gap, 2), classification=classification, score=max(0, min(100, score)), reason=reason)


def sessions_for_skill(sessions: List[Session], skill: Skill) -> List[Session]:
    ids = {skill.id, skill.name}
    return sorted([s for s in sessions if s.skill_id in ids], key=lambda s: s.sort_key())


def consecutive(sessions: List[Session], success: bool, scaffold: Optional[str] = None) -> int:
    count = 0
    for session in reversed(sessions):
        if session.success != success:
            break
        if scaffold is not None and session.scaffold != scaffold:
            break
        count += 1
    return count


def independent_success_streak(sessions: List[Session]) -> int:
    count = 0
    for session in reversed(sessions):
        if session.success and session.scaffold == "none":
            count += 1
        else:
            break
    return count


def trend_for_skill(skill: Skill, sessions: List[Session], internalization_threshold: int = 10) -> SkillTrend:
    if not sessions:
        return SkillTrend(skill, "no_history", 0, 0, 0, 0.0, "No practice sessions recorded yet.")
    recent = sessions[-8:]
    successes = sum(1 for s in recent if s.success)
    rate = successes / len(recent)
    success_streak = consecutive(sessions, True)
    failure_streak = consecutive(sessions, False)
    independent = independent_success_streak(sessions)
    confidence_drop = False
    confidences = [s.confidence for s in sessions if s.confidence is not None]
    if len(confidences) >= 2 and confidences[-1] <= confidences[0] - 2:
        confidence_drop = True
    if independent >= internalization_threshold:
        status = "independent_mastery"
        evidence = f"{independent} consecutive successes without scaffolding."
    elif failure_streak >= 2 or confidence_drop:
        status = "struggling"
        evidence = f"{failure_streak} consecutive failures" + (" and confidence dropped." if confidence_drop else ".")
    elif success_streak >= 3 and rate >= 0.75:
        status = "consolidation"
        evidence = f"{success_streak} consecutive successes and {rate:.0%} recent success rate."
    else:
        status = "developing"
        evidence = f"Recent success rate is {rate:.0%}."
    return SkillTrend(skill, status, success_streak, failure_streak, independent, round(rate, 2), evidence)


def recommend_support(fit: ZPDFit, trend: SkillTrend, fade_after: int = 3) -> SupportAdvice:
    task = fit.task
    current_idx = scaffold_index(task.support)
    recommended_idx = current_idx
    actions: List[str] = []
    fade = False
    re_scaffold = False

    if fit.classification == "too_hard" or trend.status == "struggling":
        recommended_idx = min(3, current_idx + 1)
        re_scaffold = True
        actions.extend([
            "Use modeling: review a worked example before attempting the task.",
            "Add prompts: write the first step and success criteria before starting.",
            "Use a checklist to reduce working-memory load.",
            "Seek peer/MKO help for one observed attempt.",
        ])
    elif trend.consecutive_successes >= fade_after and current_idx > 0:
        recommended_idx = current_idx - 1
        fade = True
        actions.extend([
            "Fade one support level because repeated success shows consolidation.",
            "Keep only a checklist or brief prompt for the next attempt.",
        ])
    elif fit.classification == "too_easy":
        recommended_idx = max(0, current_idx - 1)
        actions.extend([
            "Increase task difficulty or combine with a weaker sub-skill.",
            "Remove unnecessary scaffolds to restore challenge.",
        ])
    else:
        actions.extend([
            "Stay in the ZPD with the current support level.",
            "After the attempt, record success/failure and confidence.",
        ])
    if trend.status == "independent_mastery":
        recommended_idx = 0
        actions.append("Treat this as internalized; schedule spaced practice rather than heavy scaffolding.")
    return SupportAdvice(task, task.support, scaffold_from_index(recommended_idx), actions, fade=fade, re_scaffold=re_scaffold)


def analyze(dataset: Dataset, fade_after: int = 3, internalization_threshold: int = 10, max_plan: int = 5) -> AnalysisResult:
    result = AnalysisResult(dataset=dataset)
    skill_map = dataset.skill_map()
    for skill in dataset.skills:
        result.trends.append(trend_for_skill(skill, sessions_for_skill(dataset.sessions, skill), internalization_threshold))
    trend_map: Dict[str, SkillTrend] = {t.skill.id: t for t in result.trends}
    for task in dataset.tasks:
        skill = skill_map.get(task.skill_id)
        if not skill:
            result.warnings.append(f"Task '{task.name}' references unknown skill '{task.skill_id}'.")
            continue
        fit = classify_zpd(skill, task)
        result.fits.append(fit)
        result.advice.append(recommend_support(fit, trend_map.get(skill.id, trend_for_skill(skill, [])), fade_after))
    zpd = [f for f in result.fits if f.classification == "zpd"]
    if zpd:
        result.plan = sorted(zpd, key=lambda f: (-f.score, f.task.difficulty))[:max_plan]
    else:
        result.plan = sorted(result.fits, key=lambda f: (abs(f.gap), -f.score))[:max_plan]
    return result
