"""Select bundled synthetic evidence without access to evaluation labels."""

import os

DATASET_ENV = "PIPELINE_RESCUE_DATASET"
VERSIONS = ("v1", "v2", "holdout")


def select_dataset(version=None):
    selected = os.environ.get(DATASET_ENV, "v1") if version is None else version
    if selected not in VERSIONS:
        raise ValueError("Choose dataset v1, v2 or holdout.")
    return selected


def dataset_directory(version):
    return () if select_dataset(version) == "v1" else ("datasets", version)


def case_count(version):
    return 8 if select_dataset(version) == "holdout" else 20
