"""Static checks only. These tests never contact GitHub."""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml", reason="Install requirements-dev.txt to check workflow YAML")

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def test_review_only_workflow():
    workflow = yaml.safe_load((WORKFLOWS / "race-day.yml").read_text(encoding="utf-8"))
    triggers = workflow["on"]
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    assert triggers["schedule"] == [{"cron": "0 6 * * *"}, {"cron": "0 22 * * 0"}]
    year = triggers["workflow_dispatch"]["inputs"]["year"]
    assert year["default"] == "" and not year["required"]
    assert workflow["permissions"] == {"contents": "read", "issues": "write"}
    assert workflow["concurrency"]["cancel-in-progress"] is False
    assert set(workflow["jobs"]) == {"review"}
    job = workflow["jobs"]["review"]
    assert "permissions" not in job and "environment" not in job
    steps = job["steps"]
    actions = {s["uses"].split("@")[0]: s for s in steps if "uses" in s}
    assert set(actions) == {"actions/checkout", "actions/setup-python", "actions/cache", "actions/upload-artifact"}
    assert actions["actions/setup-python"]["with"]["python-version"] == "3.12"
    cache = actions["actions/cache"]["with"]
    assert ".cache/openf1" in cache["path"]
    assert "env.YEAR" in cache["restore-keys"] and "github.run_id" in cache["key"]
    assert cache["key"].startswith(cache["restore-keys"])
    artifact = actions["actions/upload-artifact"]
    assert artifact["with"]["retention-days"] == 14
    for path in ("out/raceday/", "web/data/${{ steps.race.outputs.slug }}/", "/*.png"):
        assert path in artifact["with"]["path"]
    issue, = [s for s in steps if "gh issue create" in s.get("run", "")]
    assert issue["if"] == artifact["if"] == "steps.race.outputs.slug != ''"
    assert issue["env"]["GITHUB_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert "state=all" in issue["run"] and "--paginate" in issue["run"]
    assert 'title="Race-day review: $SLUG"' in issue["run"] and "grep -Fxq" in issue["run"]
    assert '--body-file "out/raceday/$SLUG/summary.md"' in issue["run"]
    commands = "\n".join(step.get("run", "") for step in steps)
    assert "date -u +%Y" in commands and 'python -m slipstream raceday --year "$YEAR"' in commands
    for forbidden in ("pages", "deploy", "git commit", "git push", "git add"):
        assert forbidden not in str(job).lower()


def test_pages_stays_manual_only():
    pages = yaml.safe_load((WORKFLOWS / "pages.yml").read_text(encoding="utf-8"))
    # YAML 1.1 treats an unquoted on as True.
    assert set(pages.get("on", pages.get(True))) == {"workflow_dispatch"}
