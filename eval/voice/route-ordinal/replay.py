"""Reproduce the two frozen route-ordinal results using only local Git objects and test doubles."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
COMMITS = {
    "baseline": "1c53eb41f77d6bc703c3d18d81fee37af085da79",
    "candidate": "b1a189747b9634d197bf2152ad88adcc72d1e993",
}
HARNESS = "tests/test_api/test_voice_booking_graph.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", type=Path, default=Path.cwd(), help="local checkout containing both commits"
    )
    args = parser.parse_args()
    output = Path(tempfile.mkdtemp(prefix="route-ordinal-results-"))
    print(f"Results directory: {output}", flush=True)
    for version, commit in COMMITS.items():
        with tempfile.TemporaryDirectory(prefix="route-ordinal-source-") as directory:
            work = Path(directory)
            archive = work / "snapshot.zip"
            tree = work / "tree"
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(args.repo),
                    "archive",
                    "--format=zip",
                    "-o",
                    str(archive),
                    commit,
                    "--",
                    "src",
                    HARNESS,
                    "docs/contracts/reference",
                    "prompts",
                ],
                check=True,
            )
            with ZipFile(archive) as snapshot:
                snapshot.extractall(tree)
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(HERE / "probe.py"),
                    version,
                    str(tree),
                    str(output / f"{version}.json"),
                ],
                check=True,
                cwd=tree,
            )


if __name__ == "__main__":
    main()
