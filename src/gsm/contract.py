"""Canonical GSM wire schemas shared by HTTP and persistence validation."""

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

_REFERENCE = Path(__file__).resolve().parents[2] / "docs/contracts/reference"
CONTRACT = json.loads((_REFERENCE / "openapi.json").read_text(encoding="utf8"))


def validator(schema: dict) -> Draft202012Validator:
    """Bind a schema to the canonical definitions and format checkers."""
    return Draft202012Validator(
        {**schema, "components": CONTRACT["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


@lru_cache
def snapshot_validator() -> Draft202012Validator:
    """Validate the versioned stored snapshot, including internal fields."""
    return validator({"$ref": "#/components/schemas/StoredDialogueStateSnapshot"})
