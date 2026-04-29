# GitHub Action Build Recipe

## Step 1: Scaffold
```bash
cp -r ~/builds/templates/github-action/* ~/builds/<NAME>/
cd ~/builds/<NAME>
# Replace scaffold and Zone of Proximal Development learning scaffold GitHub Action in action.yml
```

## Step 2: Implementation
- If the action needs a runtime script, add `index.js` (Node) or `main.py` (Python)
- Update `runs` block in `action.yml` to point to the script
- For composite actions, add steps under `runs.steps`

## Step 3: Tests
- If using Node, add `package.json` + `jest` tests
- If using Python, add `tests/` + `pytest`
- For simple composite actions, manual YAML validation is acceptable

## Step 4: Verify
```bash
# Validate YAML syntax
python3 -c "import yaml; yaml.safe_load(open('action.yml'))"
# If Node script exists:
#   npm test
```

## Step 5: README
- Document inputs, outputs, usage example
