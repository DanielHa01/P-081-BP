import hashlib
import json
import re
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from .dataset import digest, read_json, resolve_ref

SCHEMA_VERSION = "1.0"
SHA256 = re.compile(r"[a-f0-9]{64}")
GIT_SHA = re.compile(r"[a-f0-9]{40}")
ROOT = Path(__file__).resolve().parents[2]


def stable_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def checksum(value):
    return hashlib.sha256(stable_bytes(value)).hexdigest()


def write_json(path, value):
    path = Path(path)
    payload = stable_bytes(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(payload)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def private_path(path):
    path = Path(path).resolve()
    if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / ".venv"):
        raise ValueError("Private evidence must stay outside the checkout or under its ignored .venv directory")
    return path


@contextmanager
def run_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".run.lock"
    try:
        with lock.open("x", encoding="ascii"):
            pass
    except FileExistsError as error:
        raise ValueError("Evidence directory is locked by another or interrupted run") from error
    try:
        yield
    finally:
        lock.unlink()


@lru_cache
def _validator(kind):
    schema = read_json(Path(__file__).with_name(f"{kind}.schema.json"))
    common = read_json(Path(__file__).with_name("common.schema.json"))
    registry = Registry().with_resource(common["$id"], Resource.from_contents(common))
    return Draft202012Validator(schema, registry=registry)


def validate_artifact(kind, artifact):
    error = next(_validator(kind).iter_errors(artifact), None)
    if error:
        raise ValueError(f"{kind} {error.json_path}: {error.message}")


def load_policy(path):
    policy = read_json(path)
    validate_artifact("policy", policy)
    pairs = [(row["case_id"], row["mode"]) for row in policy["required_cases"]]
    if len(pairs) != len(set(pairs)):
        raise ValueError("Policy contains duplicate case/mode pairs")
    return policy


def load_traces(root, ledger):
    attempts = []
    for entry in ledger:
        reference = entry.get("trace")
        if reference is None:
            continue  # An interrupted reservation remains charged and can be retried.
        path = resolve_ref(root, reference["path"])
        if digest(path) != reference["sha256"]:
            raise ValueError(f"Trace checksum mismatch: {reference['path']}")
        trace = read_json(path)
        validate_artifact("trace", trace)
        if any(trace[key] != entry[key] for key in ("case_id", "mode", "attempt_id")):
            raise ValueError(f"Trace identity mismatch: {reference['path']}")
        attempts.append((trace, reference))
    return attempts
