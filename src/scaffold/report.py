"""Markdown reporting for SCaffold."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

from .analysis import AnalysisResult


def _table_row(values):
    return "| " + " | ".join(str(v).replace("\n", " ") for v in values) + " |"


def render_markdown(result: AnalysisResult) -> str:
    total = len(result.fits)
    counts: Dict[str, int] = {"too_easy": 0, "zpd": 0, "too_hard": 0}
    for fit in result.fits:
        counts[fit.classification] = counts.get(fit.classification, 0) + 1
    pct_zpd = (counts.get("zpd", 0) / total * 100) if total else 0.0
    lines = [
        "# SCaffold ZPD Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        "## Summary",
        "",
        f"- Skills analyzed: **{len(result.dataset.skills)}**",
        f"- Tasks analyzed: **{total}**",
        f"- Sessions analyzed: **{len(result.dataset.sessions)}**",
        f"- Tasks in ZPD: **{counts.get('zpd', 0)} / {total} ({pct_zpd:.0f}%)**",
        f"- Too easy: **{counts.get('too_easy', 0)}**",
        f"- Too hard: **{counts.get('too_hard', 0)}**",
        "",
        "## ZPD Fit Scores",
        "",
        _table_row(["Task", "Skill", "Difficulty", "Support", "Effective level", "Gap", "Class", "Score"]),
        _table_row(["---", "---", "---:", "---", "---:", "---:", "---", "---:"]),
    ]
    for fit in sorted(result.fits, key=lambda f: (f.skill.name, f.task.difficulty, f.task.name)):
        lines.append(_table_row([fit.task.name, fit.skill.name, fit.task.difficulty, fit.task.support, fit.effective_level, fit.gap, fit.classification, fit.score]))

    lines.extend(["", "## Regression and Internalization Tracker", "", _table_row(["Skill", "Level", "Status", "Success streak", "Failure streak", "Independent streak", "Evidence"]), _table_row(["---", "---:", "---", "---:", "---:", "---:", "---"])])
    for trend in sorted(result.trends, key=lambda t: t.skill.name):
        lines.append(_table_row([trend.skill.name, trend.skill.level, trend.status, trend.consecutive_successes, trend.consecutive_failures, trend.independent_successes, trend.evidence]))

    lines.extend(["", "## Scaffold Support Recommendations", ""])
    for advice in result.advice:
        marker = "fade" if advice.fade else "re-scaffold" if advice.re_scaffold else "maintain"
        lines.extend([
            f"### {advice.task.name}",
            "",
            f"- Current support: **{advice.current_support}**",
            f"- Recommended support: **{advice.recommended_support}** ({marker})",
        ])
        for action in advice.actions:
            lines.append(f"- {action}")
        lines.append("")

    lines.extend(["## Practice Plan", ""])
    if result.plan:
        for index, fit in enumerate(result.plan, 1):
            lines.extend([
                f"{index}. **{fit.task.name}** for **{fit.skill.name}** — {fit.classification}, score {fit.score}.",
                f"   - Why: {fit.reason}; difficulty {fit.task.difficulty}, effective level {fit.effective_level}.",
                "   - Log the session with success, scaffold used, confidence, and stress.",
            ])
    else:
        lines.append("No tasks were available. Add tasks.json/csv to generate a plan.")

    if result.warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in result.warnings:
            lines.append(f"- {warning}")

    lines.extend([
        "",
        "## How to Improve the Data",
        "",
        "Keep `.scaffold/skills.json`, `.scaffold/tasks.json`, and `.scaffold/sessions.json` up to date. The most useful session fields are `skill_id`, `task_id`, `success`, `scaffold`, `confidence`, `stress`, and `date`.",
        "",
    ])
    return "\n".join(lines)
