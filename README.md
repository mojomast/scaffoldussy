# SCaffold ZPD GitHub Action

SCaffold is a Python command line tool and composite GitHub Action for repository-based learning analytics. It reads learner skill, task, and practice-session files from a directory such as `.scaffold/`, applies Vygotsky-inspired Zone of Proximal Development (ZPD) rules, and writes a normal Markdown report such as `SCAFFOLD-REPORT.md`.

The project adapts an interactive skill-building concept into a CI-friendly analyzer: your repository stores simple JSON or CSV records; the action runs on push or pull request; the report explains which tasks are too easy, in the ZPD, or too hard; and it recommends scaffolds that should be added, maintained, or faded.

## Core instruments

1. **ZPD Fit Score** — compares learner skill level, task difficulty, and current support. Tasks are classified as `too_easy`, `zpd`, or `too_hard` with a 0-100 score.
2. **Scaffold Support Recommender** — recommends modeling, prompts, checklists, peer/MKO help, and support fading after repeated success.
3. **Regression/Internalization Tracker** — detects struggling, consolidation, and independent mastery from practice-session history.
4. **Practice Plan Generator** — chooses next ZPD-appropriate tasks and writes them into a Markdown report.

## Repository data format

Create a directory named `.scaffold/` in your repository. You may use JSON or CSV. JSON can be split across files or combined in one `scaffold.json` file.

### JSON example

```json
{
  "skills": [
    {"id": "knife", "name": "Knife skills", "level": 4, "confidence": 6, "category": "Cooking"},
    {"id": "sauce", "name": "Sauce making", "level": 2, "confidence": 4, "category": "Cooking"}
  ],
  "tasks": [
    {"id": "dice-onion", "name": "Dice an onion in 60 seconds", "skill_id": "knife", "difficulty": 5, "support": "partial"},
    {"id": "hollandaise", "name": "Make hollandaise", "skill_id": "sauce", "difficulty": 5, "support": "full"}
  ],
  "sessions": [
    {"skill_id": "knife", "task_id": "dice-onion", "success": true, "scaffold": "partial", "confidence": 6, "stress": 3, "date": "2026-04-20"},
    {"skill_id": "knife", "task_id": "dice-onion", "success": true, "scaffold": "partial", "confidence": 7, "stress": 2, "date": "2026-04-22"}
  ]
}
```

### Split JSON files

- `.scaffold/skills.json` — array of skills or an object with a `skills` array
- `.scaffold/tasks.json` — array of tasks or an object with a `tasks` array
- `.scaffold/sessions.json` — array of sessions or an object with a `sessions` array

### CSV files

Use filenames containing `skills`, `tasks`, and `sessions` so the loader can infer record type.

`skills.csv`:

```csv
id,name,level,confidence,category
french-speaking,French speaking,3,5,Language
```

`tasks.csv`:

```csv
id,name,skill_id,difficulty,support
order-coffee,Order coffee without notes,french-speaking,4,minimal
```

`sessions.csv`:

```csv
skill_id,task_id,success,scaffold,confidence,stress,date
french-speaking,order-coffee,true,minimal,6,4,2026-04-21
```

### Field notes

- Skill levels and task difficulties are clamped to 1-10.
- Support levels are `none`, `minimal`, `partial`, or `full`.
- Common aliases such as `independent`, `checklist`, `hints`, and `modeling` are normalized.
- Session dates are sorted lexically, so ISO dates or datetimes are recommended.

## GitHub Action usage

Add a workflow such as `.github/workflows/scaffold.yml`:

```yaml
name: SCaffold ZPD Report
on:
  pull_request:
  push:
    branches: [main]

jobs:
  scaffold:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: your-org/your-repo@v1
        with:
          input-dir: .scaffold
          output: SCAFFOLD-REPORT.md
          fade-after: '3'
          internalization-threshold: '10'
          max-plan: '5'
      - uses: actions/upload-artifact@v4
        with:
          name: scaffold-report
          path: SCAFFOLD-REPORT.md
```

The action is composite. It installs the Python package from the action directory and maps action inputs to CLI flags.

## Local CLI usage

Install and run locally:

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/scaffold --input-dir .scaffold --output SCAFFOLD-REPORT.md
```

Equivalent module invocation:

```bash
PYTHONPATH=src python3 -m scaffold --input-dir .scaffold --output SCAFFOLD-REPORT.md
```

Useful options:

```text
--fade-after N                 consecutive successes before support fades
--internalization-threshold N  independent successes required for mastery
--max-plan N                   maximum next tasks in the practice plan
--fail-on-too-hard             make CI fail when any task is too hard
```

## Report sections

The generated report includes:

- Summary counts for skills, tasks, sessions, and percentage of tasks in the ZPD
- ZPD fit table with effective scaffolded level, gap, classification, and score
- Regression/internalization tracker for every skill
- Scaffold support recommendations for every task
- A short prioritized practice plan
- Warnings for tasks that reference unknown skills

## Development and tests

Run the test suite:

```bash
python3 -m venv .venv
.venv/bin/pip install -e . pytest
.venv/bin/pytest tests/ -q
PYTHONPATH=src python3 -m scaffold --help
```

The implementation uses Python standard library data handling plus PyYAML for safe action metadata parsing in tests and common GitHub Action tooling.
