"""Command line interface for SCaffold."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .analysis import analyze
from .io import load_dataset
from .report import render_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scaffold",
        description="Analyze repo-stored learning data with Vygotsky/ZPD scaffolding rules and write a Markdown report.",
    )
    parser.add_argument("--input-dir", "--path", dest="input_dir", default=".scaffold", help="Directory or JSON/CSV file containing skills, tasks, and sessions (default: .scaffold).")
    parser.add_argument("--output", default="SCAFFOLD-REPORT.md", help="Markdown report path (default: SCAFFOLD-REPORT.md).")
    parser.add_argument("--fade-after", type=int, default=3, help="Consecutive successes before fading one support level (default: 3).")
    parser.add_argument("--internalization-threshold", type=int, default=10, help="Independent successes required for mastery (default: 10).")
    parser.add_argument("--max-plan", type=int, default=5, help="Maximum recommended next tasks (default: 5).")
    parser.add_argument("--fail-on-too-hard", action="store_true", help="Exit non-zero when any task is too hard, useful for strict CI gates.")
    parser.add_argument("--version", action="version", version=f"scaffold {__version__}")
    return parser


def run(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.input_dir)
    result = analyze(dataset, fade_after=max(1, args.fade_after), internalization_threshold=max(1, args.internalization_threshold), max_plan=max(1, args.max_plan))
    markdown = render_markdown(result)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(markdown, encoding="utf-8")
    print(f"SCaffold report written to {output}")
    print(f"Analyzed {len(dataset.skills)} skills, {len(dataset.tasks)} tasks, {len(dataset.sessions)} sessions")
    if args.fail_on_too_hard and any(f.classification == "too_hard" for f in result.fits):
        print("One or more tasks are too hard for the current scaffolded level", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except Exception as exc:  # noqa: BLE001 - CLI should present clear errors.
        print(f"scaffold: error: {exc}", file=sys.stderr)
        return 1
