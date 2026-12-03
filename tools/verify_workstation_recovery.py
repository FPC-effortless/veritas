"""Rehearse an installed, single-workspace TrainLab/Forge recovery on local Linux."""

from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import secrets
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


class RehearsalError(Exception):
    """A required observation was missing or contradicted."""


def require(condition, message):
    if not condition:
        raise RehearsalError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(checkout, *args):
    return subprocess.check_output(["git", "-C", str(checkout), *args], timeout=30)


def verify_sources(checkout, expected_revision, work):
    """Compare every shipped application payload with the pinned commit's blobs."""
    head = git(checkout, "rev-parse", "--verify", "HEAD").decode().strip()
    require(head == expected_revision, "Checkout differs from the full expected revision")
    git_format = git(checkout, "rev-parse", "--show-object-format").decode().strip()
    require(git_format in {"sha1", "sha256"}, "Unsupported Git object format")
    inventories = {}
    for component, package, distribution in (
        ("trainlab", "trainlab", "trainlab-local"),
        ("forge", "forge_data", "forge-temporal-data"),
    ):
        prefix = f"integrations/{component}/src/{package}/"
        tree = git(checkout, "ls-tree", "-rz", head, "--", prefix)
        expected = {}
        for entry in tree.split(b"\0"):
            if entry:
                metadata, path = entry.split(b"\t", 1)
                mode, kind, object_id = metadata.split()
                require(
                    kind == b"blob" and mode in {b"100644", b"100755"},
                    "Package contains a non-regular source entry",
                )
                expected[path.decode().removeprefix(prefix)] = object_id.decode()
        require(bool(expected), f"Missing tracked sources for {package}")
        dist = importlib.metadata.distribution(distribution)
        root = Path(dist.locate_file(package)).resolve(strict=True)
        spec = importlib.util.find_spec(package)
        require(
            spec and spec.origin and Path(spec.origin).resolve() == root / "__init__.py",
            f"Imported {package} differs from the installed distribution",
        )
        require(
            root.is_relative_to(Path(sys.prefix).resolve()), "Use a dedicated virtual environment"
        )
        manifest = {}
        for file in root.rglob("*"):
            require(not file.is_symlink(), f"Unexpected symbolic link in {package}")
            if file.is_dir():
                continue
            relative = file.relative_to(root)
            if relative.parent.name == "__pycache__" and file.suffix == ".pyc":
                continue
            name = relative.as_posix()
            require(
                file.is_file() and name in expected, f"Unexpected installed file: {package}/{name}"
            )
            content = file.read_bytes()
            blob = b"blob " + str(len(content)).encode() + b"\0" + content
            require(
                hashlib.new(git_format, blob).hexdigest() == expected[name],
                f"Installed payload differs from checkout: {package}/{name}",
            )
            manifest[name] = sha(content)
        require(expected.keys() == manifest.keys(), f"Missing installed files for {package}")
        inventories[distribution] = {
            "version": dist.version,
            "files_matched_git": len(manifest),
            "payload_manifest_sha256": sha(json.dumps(manifest, sort_keys=True).encode()),
        }
    waitress = importlib.metadata.distribution("waitress")
    server_pin = git(checkout, "show", f"{head}:integrations/trainlab/requirements-server.txt")
    requirement = [
        line.split()
        for line in server_pin.decode().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    require(
        len(requirement) == 1
        and requirement[0][0] == f"waitress=={waitress.version}"
        and len(requirement[0]) == 2
        and requirement[0][1].startswith("--hash=sha256:"),
        "Installed Waitress version differs from the source-pinned requirement",
    )
    server_spec = importlib.util.find_spec("waitress")
    server_root = Path(waitress.locate_file("waitress")).resolve(strict=True)
    require(
        server_spec
        and server_spec.origin
        and Path(server_spec.origin).resolve() == server_root / "__init__.py"
        and server_root.is_relative_to(Path(sys.prefix).resolve()),
        "Unexpected Waitress import",
    )
    server_manifest = {
        path.relative_to(server_root).as_posix(): sha(path.read_bytes())
        for path in server_root.rglob("*")
        if path.is_file() and path.suffix != ".pyc"
    }
    inventories["waitress"] = {
        "version": waitress.version,
        "installed_payload_manifest_sha256": sha(
            json.dumps(server_manifest, sort_keys=True).encode()
        ),
        "expected_wheel_sha256": requirement[0][1].removeprefix("--hash=sha256:"),
    }
    # Run the exact demonstration from Git, even with unrelated edits in the checkout.
    fixture = work / "dataset_quickstart.py"
    fixture.write_bytes(
        git(checkout, "show", f"{head}:integrations/forge/examples/dataset_quickstart.py")
    )
    return inventories, fixture


def run_json(args, env, work):
    result = subprocess.run(args, env=env, cwd=work, capture_output=True, check=True, timeout=90)
    return json.loads(result.stdout)


def wait_until(test, description):
    end = time.monotonic() + 25
    while time.monotonic() < end:
        if test():
            return
        time.sleep(0.1)
    raise RehearsalError(f"Timed out waiting for {description}")


@contextlib.contextmanager
def serve(work, store, authorization, env):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(path, expected=200, *, body=None, token=None, authenticated=True):
        headers = {"Authorization": authorization} if authenticated else {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if token is not None:
            headers["X-TrainLab-Token"] = token
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(base + path, data=data, headers=headers)
        try:
            response = opener.open(req, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            require(
                response.status == expected,
                f"{path.split('?')[0]} returned {response.status}, expected {expected}",
            )
            return json.load(response)

    command = [
        sys.executable,
        "-I",
        "-m",
        "trainlab",
        "serve",
        "--production",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--auth-file",
        str(work / "users.json"),
        "--runs",
        str(store),
        "--experiments",
        str(work / "recipes"),
        "--forge-workspace",
        str(work / "forge"),
    ]
    process = subprocess.Popen(
        command, env=env, cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:

        def healthy():
            require(process.poll() is None, "Production server exited during startup")
            try:
                return request("/healthz", authenticated=False)["status"] == "ok"
            except urllib.error.URLError:
                return False

        wait_until(healthy, "loopback health")
        yield request
    finally:
        if process.poll() is None:
            process.terminate()
        try:
            require(process.wait(timeout=15) == 0, "Production server failed graceful shutdown")
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise RehearsalError("Production server exceeded shutdown timeout") from None


def verify_runs(request, ids):
    rows = request("/api/state")["runs"]
    require(sorted(row["id"] for row in rows) == ids, "Stored run identities changed")
    require(all(row["status"] == "succeeded" for row in rows), "A constructed fit failed")
    require(
        all(request("/api/verify?id=" + rid)["valid"] for rid in ids), "Run verification failed"
    )


def file_digests(root):
    return {
        p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()
    }


def rehearse(args, work):
    inventory, fixture = verify_sources(args.checkout, args.expected_revision, work)
    from forge_data.core import canonical
    from trainlab.production import create_credentials

    # The reviewed fixtures operate on local synthetic data; never forward account credentials.
    env = {
        "HOME": str(work),
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.defpath,
        "TMPDIR": str(work),
        "NO_PROXY": "*",
        "no_proxy": "*",
        "LANG": "C.UTF-8",
    }
    cli = [sys.executable, "-I", "-m", "trainlab"]
    runs = work / "runs"
    restored = work / "restored"
    password = secrets.token_urlsafe(32)
    authorization = "Basic " + base64.b64encode(("fixture-operator:" + password).encode()).decode()
    credentials = work / "users.json"
    create_credentials(credentials, "fixture-operator", password)
    require(
        stat.S_IMODE(credentials.stat().st_mode) == 0o600, "Private credential permissions required"
    )
    demo = run_json(
        [sys.executable, "-I", fixture, "--output", work / "recipes", "--run"], env, work
    )
    require(len(demo["run_ids"]) == 2, "Expected two initial constructed fits")
    shutil.copytree(work / "recipes" / "runs", runs)
    with serve(work, runs, authorization, env) as request:
        request("/api/state", 401, authenticated=False)
        request("/api/forge/state", 401, authenticated=False)
        state = request("/api/state")
        require(len(state["runs"]) == 2, "Unexpected initial count")
        old_token = state["token"]
        recipe = {"experiment": "linear.json"}
        request("/api/run", 403, body=recipe)
        request("/api/run", 202, body=recipe, token=old_token)

        def finished():
            state = request("/api/state")
            return len(state["runs"]) == 3 and not state["busy"]

        wait_until(finished, "approved recipe completion")
        ids = sorted(row["id"] for row in request("/api/state")["runs"])
        verify_runs(request, ids)
        source = request("/api/forge/example")
        request("/api/forge/releases", 202, body=source, token=request("/api/forge/state")["token"])

        def released():
            state = request("/api/forge/state")
            return len(state["releases"]) == 1 and not state["busy"]

        wait_until(released, "constructed Forge release")
        release_id = request("/api/forge/state")["releases"][0]["id"]
        release_path = "/api/forge/detail?id=" + release_id
        release = request(release_path)
        manifest_pin = sha(canonical(release["manifest"]))
        require(
            release["manifest_sha256"] == manifest_pin
            and release["records"] == 30
            and sum(release["manifest"]["records"].values()) == 30,
            "Forge dataset detail failed its expected manifest or record count",
        )
    with serve(work, runs, authorization, env) as request:
        require(request("/api/state")["token"] != old_token, "Process token did not rotate")
        request("/api/run", 403, body=recipe, token=old_token)
        verify_runs(request, ids)
        # The detail route reopens the dataset and verifies every partition against its manifest.
        restarted_release = request(release_path)
        require(
            restarted_release["id"] == release_id
            and restarted_release["records"] == 30
            and restarted_release["manifest_sha256"] == manifest_pin
            and sha(canonical(restarted_release["manifest"])) == manifest_pin,
            "Restarted Forge dataset failed verification against its original pin",
        )
    archive = work / "runs.zip"
    backup = run_json([*cli, "backup", archive, "--runs", runs], env, work)
    require(stat.S_IMODE(archive.stat().st_mode) == 0o600, "Private backup permissions required")
    digest = sha(archive.read_bytes())
    require(backup["sha256"] == digest and backup["runs"] == 3, "Incorrect backup receipt")
    bad = subprocess.run(
        [*cli, "restore", archive, "--runs", work / "wrong-pin", "--sha256", "0" * 64],
        env=env,
        cwd=work,
        capture_output=True,
        timeout=30,
    )
    require(bad.returncode and not (work / "wrong-pin").exists(), "Unpinned restore was accepted")
    outcome = run_json(
        [*cli, "restore", archive, "--runs", restored, "--sha256", digest], env, work
    )
    require(outcome["runs"] == 3, "Incorrect restored count")
    require(
        run_json([*cli, "health", "--runs", restored], env, work)["status"] == "ok",
        "Restored store unhealthy",
    )
    before = file_digests(runs)
    require(before == file_digests(restored), "Restored file identities differ")
    # Remove the previous store's path so a server falling back to it cannot satisfy verification.
    preserved = work / "previous-run-store"
    runs.rename(preserved)
    with serve(work, restored, authorization, env) as request:
        verify_runs(request, ids)
    require(not runs.exists() and file_digests(preserved) == before, "Previous store was reused")
    device = work.stat().st_dev
    return {
        "scope": "private Linux loopback, constructed TrainLab/Forge fixtures",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "checkout": args.expected_revision,
        "installed_packages": inventory,
        "host_label_supplied_by_operator": args.host_label,
        "os": platform.system(),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "uid": os.getuid(),
        "filesystem_device_major_minor": f"{os.major(device)}:{os.minor(device)}",
        "anonymous_api_denial": True,
        "protected_launch_token_checks": True,
        "distinct_server_lifetimes": 3,
        "verified_runs": len(ids),
        "verified_forge_release_records": 30,
        "forge_release_persisted_across_process_restart": True,
        "forge_manifest_sha256_reverified_after_restart": manifest_pin,
        "original_run_path_unavailable_at_restored_startup": True,
        "backup_sha256": digest,
        "backup_bytes": archive.stat().st_size,
        "backup_mode": "0600",
        "wrong_hash_restore_rejected": True,
        "restored_regular_files_byte_identical": len(before),
        "restored_store_served_and_reverified": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--expected-revision", required=True, help="Full reviewed Git commit ID")
    parser.add_argument(
        "--work-parent",
        type=Path,
        required=True,
        help="Private existing directory on the target volume",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON receipt in an existing directory"
    )
    parser.add_argument(
        "--host-label", default=None, help="Optional operator-chosen alias, included in the receipt"
    )
    args = parser.parse_args()
    require(
        sys.platform.startswith("linux") and sys.prefix != sys.base_prefix,
        "Use a dedicated Linux virtual environment",
    )
    require(sys.flags.isolated and not sys.flags.optimize, "Invoke python -I without optimization")
    parent = args.work_parent.resolve(strict=True)
    info = parent.stat()
    require(
        parent.is_dir() and info.st_uid == os.getuid() and not (info.st_mode & 0o077),
        "Work parent must be an existing private directory owned by this account (mode 0700)",
    )
    output = args.output.absolute()
    require(
        output.parent.is_dir() and not os.path.lexists(output),
        "Choose a new receipt in an existing directory",
    )
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="veritas-recovery-", dir=parent) as scratch:
        result = rehearse(args, Path(scratch))
    # Publish the completed receipt without overwriting an earlier rehearsal.
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as stage:
        staged = Path(stage.name)
        try:
            stage.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
            stage.flush()
            os.fsync(stage.fileno())
            os.link(staged, output)
        finally:
            staged.unlink()
    print(f"Rehearsal passed. Receipt: {output}")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        KeyError,
        RehearsalError,
        subprocess.SubprocessError,
        importlib.metadata.PackageNotFoundError,
    ) as error:
        print(f"Rehearsal failed: {error}", file=sys.stderr)
        sys.exit(1)
