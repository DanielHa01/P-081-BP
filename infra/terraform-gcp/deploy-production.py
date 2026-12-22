#!/usr/bin/python3 -I
"""Apply a rehearsed GitHub Actions release to the GSM-08 production VM."""

import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path
from zipfile import ZipFile

REPO = "AI20K-Build-Phase-Cohort-5/P-081"
REPO_ID = 1447826411
WORKFLOW = ".github/workflows/deploy.yml"
ORIGIN = "https://gsm08-p081.duckdns.org"
CONFIG = Path("/var/lib/gsm08-migration/cutover-8a5658a-va2/production/compose.json")
WEB = Path("/srv/gsm08-production-va2-map-20261208")
PROJECT = "gsm08-gcp-live-va2"
DOCKER = "/usr/bin/docker"
FILES = ("gsm08-image.tar.gz", "gsm08-web.tar.gz", "REVISION", "SHA256SUMS")
MAX_DOWNLOAD = 8 * 1024**3
MAX_WEB_BYTES = 128 * 1024**2
MAX_WEB_MEMBERS = 8192
MIGRATION_DIGEST = """
import hashlib, json
from pathlib import Path
files = sorted(Path('/app/src/gsm/migrations').glob('*.sql'))
assert files
print(json.dumps({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}))
"""


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class DownloadRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(newurl.startswith("https://"), "GitHub redirected outside HTTPS")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None:
            redirected.remove_header("Authorization")
        return redirected


def github(token, path):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/{path}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), DownloadRedirect()).open(request, timeout=45)


def github_json(token, path):
    with github(token, path) as response:
        return json.load(response)


def require_current_main(token, sha):
    require(github_json(token, "branches/main")["commit"]["sha"] == sha, "main has advanced")


def get_artifact(token, sha, run_id, attempt):
    run_path = f"actions/runs/{run_id}"
    run = github_json(token, run_path)
    require(
        run["head_repository"]["id"] == REPO_ID
        and run["head_branch"] == "main"
        and run["head_sha"] == sha
        and run["event"] == "workflow_dispatch"
        and run["path"] == WORKFLOW
        and run["run_attempt"] == int(attempt),
        "Unexpected GitHub workflow run",
    )
    jobs = github_json(token, f"{run_path}/attempts/{attempt}/jobs")["jobs"]
    require(
        any(job["name"] == "stage-candidate" and job["conclusion"] == "success" for job in jobs),
        "Release rehearsal has not passed",
    )
    require(
        any(job["name"] == "production" and job["status"] == "in_progress" for job in jobs),
        "Production job is not running for this attempt",
    )
    artifacts = github_json(token, f"{run_path}/artifacts")["artifacts"]
    matches = [item for item in artifacts if item["name"] == f"gsm08-release-{sha}" and not item["expired"]]
    require(len(matches) == 1, "Rehearsed release artifact is absent or ambiguous")
    return matches[0]


def digest(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def download_release(token, sha, run_id, attempt, work):
    artifact = get_artifact(token, sha, run_id, attempt)
    size = artifact["size_in_bytes"]
    expected = artifact["digest"]
    require(0 < size <= MAX_DOWNLOAD and re.fullmatch(r"sha256:[0-9a-f]{64}", expected), "Invalid artifact metadata")
    require(shutil.disk_usage(work).free > 2 * size, "Insufficient space to download and unpack the release")
    archive = work / "release.zip"
    with github(token, f"actions/artifacts/{artifact['id']}/zip") as response, archive.open("xb") as output:
        remaining = size
        for chunk in iter(lambda: response.read(1024**2), b""):
            remaining -= len(chunk)
            require(remaining >= 0, "Artifact exceeds declared size")
            output.write(chunk)
    require(remaining == 0 and f"sha256:{digest(archive)}" == expected, "GitHub artifact checksum mismatch")
    with ZipFile(archive) as bundle:
        require(sum(bundle.getinfo(name).file_size for name in FILES) <= size, "Release files exceed declared size")
        for name in FILES:
            require(bundle.namelist().count(name) == 1, f"Invalid archive entry: {name}")
            entry = bundle.getinfo(name)
            require(entry.file_size <= size, f"Invalid archive size: {name}")
            with bundle.open(entry) as source, (work / name).open("xb") as target:
                shutil.copyfileobj(source, target)
    archive.unlink()
    require((work / "REVISION").read_text().strip() == sha, "Artifact revision mismatch")
    checksum_lines = [f"{digest(work / name)}  {name}" for name in FILES[:3]]
    require((work / "SHA256SUMS").read_text().splitlines() == checksum_lines, "Release files failed checksum")


def docker(*args, timeout=150):
    return subprocess.check_output(
        [DOCKER, *args], text=True, timeout=timeout,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root"},
    )


def compose(*args):
    return docker("compose", "--project-name", PROJECT, "--project-directory", str(CONFIG.parent), "-f", str(CONFIG), *args)


def image_id(image):
    return docker("image", "inspect", "--format", "{{.Id}}", image).strip()


def migrations(image):
    return json.loads(docker("run", "--rm", "--network", "none", "--read-only", "--entrypoint", "python", image, "-c", MIGRATION_DIGEST))


def load_candidate(work, tag, old_image):
    image_archive = work / "gsm08-image.tar.gz"
    with tarfile.open(image_archive, "r:gz") as image:
        manifests = json.load(image.extractfile("manifest.json"))
    require(len(manifests) == 1 and manifests[0]["RepoTags"] == [tag], "Unexpected tags in image archive")
    docker("load", "--input", str(image_archive), timeout=300)
    candidate = image_id(tag)
    require(migrations(candidate) == migrations(old_image), "Database migrations differ from the running release")
    return candidate


def api_sha(origin):
    with urllib.request.urlopen(f"{origin}/ready", timeout=5) as response:
        return json.load(response)["release"]["sha"]


def public_web():
    request = urllib.request.Request(f"{ORIGIN}/", headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read(MAX_WEB_BYTES + 1)


def wait_for_api(origin, sha):
    for _ in range(12):
        try:
            if api_sha(origin) == sha:
                return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(3)
    raise RuntimeError(f"API readiness did not report {sha} at {origin}")


def web_marker(sha):
    return f'<meta name="gsm-release-sha" content="{sha}">'.encode()


def check_layout():
    for path in (CONFIG, CONFIG.parent, WEB, WEB.parent):
        st = path.lstat()
        require(not path.is_symlink() and st.st_uid == 0 and not st.st_mode & 0o022, f"Unsafe deployment path: {path}")
    require(CONFIG.is_file() and WEB.is_dir(), "Production config or web directory missing")
    require(json.loads(CONFIG.read_text())["name"] == PROJECT, "Unexpected production Compose project")
    docker("compose", "version")


def recreate_api():
    compose("up", "-d", "--no-deps", "--no-build", "--pull", "never", "api")


def stage_web(work, target, sha):
    with tarfile.open(work / "gsm08-web.tar.gz", "r:gz") as archive:
        sizes = 0
        for count, entry in enumerate(archive, 1):
            sizes += entry.size
            require(
                count <= MAX_WEB_MEMBERS and sizes <= MAX_WEB_BYTES
                and (entry.isdir() or entry.isfile()),
                "Invalid web archive",
            )
            archive.extract(entry, target, filter="data")
    require(web_marker(sha) in (target / "index.html").read_bytes(), "Web revision mismatch")
    for path in target.rglob("*"):
        path.chmod(0o755 if path.is_dir() else 0o644)
    target.chmod(0o755)


def apply_release(token, sha, run_id, attempt, work):
    old_sha = api_sha("http://127.0.0.1:18000")
    previous_public_web = hashlib.sha256(public_web()).digest()
    require(api_sha(ORIGIN) == old_sha, "Public and local API revisions differ")
    old_config = CONFIG.read_bytes()
    config = json.loads(old_config)
    container = compose("ps", "-q", "api").strip()
    require(re.fullmatch(r"[0-9a-f]{64}", container), "Expected one running API container")
    old_image = docker("inspect", "--format", "{{.Image}}", container).strip()
    previous_tag = config["services"]["api"]["image"]
    require(old_image == image_id(previous_tag), "Running API image differs from Compose configuration")

    download_release(token, sha, run_id, attempt, work)
    archive_tag = f"gsm08:{sha}"
    require(previous_tag != archive_tag, "Incoming image tag is in use by the current release")
    candidate = load_candidate(work, archive_tag, old_image)
    next_image = f"gsm08-production:{sha}-{run_id}-{attempt}"
    require(previous_tag != next_image, "This release is already deployed")
    docker("tag", candidate, next_image)
    require(image_id(previous_tag) == old_image, "Rollback image tag changed")

    with tempfile.TemporaryDirectory(prefix=".gsm08-web-release-", dir=WEB.parent) as staging:
        new_web = Path(staging)
        stage_web(work, new_web, sha)
        require_current_main(token, sha)

        # Both backups stay on their original filesystems for atomic renames.
        suffix = f".rollback-{run_id}-{attempt}"
        previous_config = CONFIG.with_name(f"{CONFIG.name}{suffix}")
        previous_web = WEB.with_name(f"{WEB.name}{suffix}")
        require(not previous_web.exists(), "Web rollback path already exists")
        with previous_config.open("xb") as backup:
            backup.write(old_config)
        config["services"]["api"]["image"] = next_image
        next_config = work / "compose.json"
        next_config.write_text(json.dumps(config) + "\n")
        try:
            os.replace(next_config, CONFIG)
            recreate_api()
            active_container = compose("ps", "-q", "api").strip()
            require(
                docker("inspect", "--format", "{{.Image}}", active_container).strip() == candidate,
                "Running candidate image mismatch",
            )
            wait_for_api("http://127.0.0.1:18000", sha)
            WEB.rename(previous_web)
            new_web.rename(WEB)
            wait_for_api(ORIGIN, sha)
            require(web_marker(sha) in public_web(), "Public web revision mismatch")
        except BaseException:
            try:
                if previous_web.exists():
                    if WEB.exists():
                        WEB.rename(new_web)
                    previous_web.rename(WEB)
            finally:
                try:
                    os.replace(previous_config, CONFIG)
                    recreate_api()
                    wait_for_api("http://127.0.0.1:18000", old_sha)
                    wait_for_api(ORIGIN, old_sha)
                except Exception as rollback_error:
                    raise RuntimeError(f"API rollback failed: {rollback_error}") from rollback_error
            require(hashlib.sha256(public_web()).digest() == previous_public_web, "Public web rollback could not be verified")
            print(f"Restored API {old_sha} and previous web files.", file=sys.stderr)
            raise
        print(f"Released {sha}. Rollback copies: {previous_config} and {previous_web}.")


def interrupted(_signum, _frame):
    raise InterruptedError("Deployment interrupted")


def main(args):
    require(os.geteuid() == 0, "Run the installed deployment command through sudo")
    os.umask(0o077)
    check_layout()
    if args == ["check"]:
        print("Production deployment entrypoint is ready.")
        return
    require(len(args) == 4 and args[0] == "deploy", "Usage: check | deploy SHA RUN_ID RUN_ATTEMPT")
    _, sha, run_id, attempt = args
    require(re.fullmatch(r"[0-9a-f]{40}", sha), "Invalid release SHA")
    require(all(re.fullmatch(r"[1-9][0-9]{0,19}", value) for value in (run_id, attempt)), "Invalid GitHub run identifier")
    token = sys.stdin.readline(1024).strip()
    require(re.fullmatch(r"[A-Za-z0-9_-]{10,512}", token), "Missing GitHub Actions token on standard input")
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, interrupted)
    with (CONFIG.parent / ".gsm08-deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix=".candidate-", dir=CONFIG.parent) as directory:
            apply_release(token, sha, run_id, attempt, Path(directory))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as error:
        sys.exit(f"Deployment failed: {error}")
