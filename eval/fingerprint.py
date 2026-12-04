"""Identify the model path from committed Git objects."""
import ast
import re

from eval.score import blob, digest, git

MODEL_FILES = frozenset({
    "app/model_client.py", "app/tool_contracts.py", "app/schemas.py", "app/trace.py",
    "app/config.py", "eval/datasets.json", "eval/cases.json", "eval/labels.json", "pyproject.toml",
})
MODEL_PREFIXES = ("app/agent", "app/mcp", "adapters/", "scenarios/")
POLICY_SETTINGS = {"MODEL", "CONFIG", "LIMITS", "MAX_REQUESTS", "MAX_REQUEST_BYTES"}
APPLICATION_FILES = frozenset({
    ".dockerignore", "Dockerfile", "compose.yml", "compose.airflow.yml", ".env.example",
    "app/main.py", "app/db.py", "app/demo_limits.py", "app/actions.py", "app/incidents.py",
    "web/demo.py", "web/index.html", "web/assets/demo.css", "web/assets/demo.js",
    "web/recordings/v2.json", "web/README.md",
    "eval/fingerprint.py", "eval/gate.py", "eval/score.py", "eval/run.py", "eval/POLICY.md",
    "eval/holdout/DESIGN.md", "eval/holdout/cases.json", "eval/holdout/labels.json",
})
DOCUMENTS = frozenset({"README.md"})
# Internal notes removed from the public repo on 2026-12-04. Their deletion is a docs-only change.
RETIRED_DOCUMENTS = frozenset({"ARCHITECTURE.md", "CODEX_INSTRUCTIONS.md", "DEPLOYMENT.md", "STATUS.md", "TASKS.md"})
SHA = re.compile(r"[0-9a-f]{40}")


def model_path(path):
    return path in MODEL_FILES or path.startswith(MODEL_PREFIXES)


def tier_one_path(path):
    """Only approved application surfaces, tests and regular records bypass a paid rerun."""
    return bool(
        path in APPLICATION_FILES or path in DOCUMENTS or path in RETIRED_DOCUMENTS
        or re.fullmatch(r"(?:docs|review)/[a-zA-Z0-9_./-]+\.md", path)
        # README screenshots only: flat PNG files in docs/screenshots, nothing else.
        or re.fullmatch(r"docs/screenshots/[a-zA-Z0-9_-]+\.png", path)
        or re.fullmatch(r"eval/reports/[a-zA-Z0-9_./-]+\.(?:json|jsonl|md|txt)", path)
        or re.fullmatch(r"tests/(?:[a-zA-Z0-9_]+/)*[a-zA-Z0-9_]+\.py", path)
        or re.fullmatch(r"sql/[a-zA-Z0-9_-]+\.sql", path)
    )


def relevant(paths):
    return any(model_path(path) or not tier_one_path(path) for path in paths)


def model_fingerprint(revision):
    if not isinstance(revision, str) or not SHA.fullmatch(revision):
        raise ValueError("Use the complete Git revision for a fingerprint.")
    entries = []
    for entry in git("ls-tree", "-r", "-z", revision).decode().split("\0"):
        if not entry:
            continue
        metadata, path = entry.split("\t", 1)
        if model_path(path):
            mode, kind, object_id = metadata.split()
            if mode != "100644" or kind != "blob":
                raise ValueError(f"Unexpected Git object on the model path: {path}.")
            entries.append((path, object_id))

    # Extract model settings without hashing unrelated scoring implementation.
    settings = {}
    for node in ast.parse(blob(revision, "eval/score.py")).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in POLICY_SETTINGS:
                    settings[target.id] = ast.dump(node.value)
    if settings.keys() != POLICY_SETTINGS:
        raise ValueError("Model settings are incomplete.")
    return digest({"model_path": sorted(entries), "model_settings": settings})


def unclassified_change(tested, reviewed):
    """Reject unreviewed paths and unexpected modes across the first-parent chain."""
    chain = git("rev-list", "--first-parent", "--parents", f"{tested}..{reviewed}").decode().splitlines()
    parent = tested
    for row in chain:
        parts = row.split()
        if len(parts) < 2:
            return "nonlinear revision history"
        # A merge commit is compared with its first parent, which covers every change the merge brought in.
        commit, parent = parts[0], parts[1]
        raw = git("diff-tree", "--no-commit-id", "--raw", "-z", "-r", "--no-renames", parent, commit)
        entries = raw.decode().rstrip("\0").split("\0") if raw else []
        for header, path in zip(entries[::2], entries[1::2], strict=True):
            modes = header[1:].split()[:2]
            if ((not model_path(path) and not tier_one_path(path))
                    or any(mode not in {"000000", "100644"} for mode in modes)):
                return path
    return None if parent == tested else "revision is outside the first-parent history"
