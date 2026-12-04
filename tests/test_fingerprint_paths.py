"""README screenshots skip the paid rerun, but only them: model inputs still trigger it."""
from eval.fingerprint import relevant, tier_one_path

SHOT = "docs/screenshots/incident-desktop.png"


def test_a_readme_screenshot_alone_needs_no_rerun():
    assert tier_one_path(SHOT)
    assert not relevant([SHOT, "README.md"])


def test_a_model_change_still_needs_a_rerun_even_with_a_screenshot_in_the_same_change():
    for model_file in ("app/model_client.py", "app/agent.py", "eval/cases.json", "pyproject.toml"):
        assert relevant([SHOT, model_file])
        assert relevant([model_file, SHOT])


def test_only_flat_pngs_in_docs_screenshots_are_covered():
    for path in (
        "docs/screenshots/sub/incident.png",   # no sub-folders
        "docs/screenshots/incident.png.py",    # not a png
        "docs/screenshots/incident.svg",       # other image types are not covered
        "docs/other/incident.png",             # other folders are not covered
        "screenshots/incident.png",
        "docs/screenshots/../app/agent.png",
    ):
        assert not tier_one_path(path), path
        assert relevant([path]), path


def test_removing_the_retired_internal_notes_needs_no_rerun():
    retired = ["ARCHITECTURE.md", "CODEX_INSTRUCTIONS.md", "DEPLOYMENT.md", "STATUS.md", "TASKS.md"]
    assert not relevant(retired)
    assert relevant(retired + ["app/model_client.py"])
    assert relevant(["NOTES.md"])  # other root files still need review
