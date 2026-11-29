#!/usr/bin/env python3
"""Read-only native Rust archive and startup validation for pull requests."""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess  # nosec B404
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path
from types import SimpleNamespace
from urllib import parse

class PreparationError(Exception):
    """A condition requires attention; never silently relax the contract."""


def require(condition, message):
    if not condition:
        raise PreparationError(message)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":")
    ).encode()


def run(*args, data=None, env=None, cwd=None):
    # Executables and argv come from reviewed release code or its validated policy.
    result = subprocess.run(  # nosec B603
        args, input=data, capture_output=True, cwd=cwd, env=env
    )
    require(
        result.returncode == 0,
        f"{args[0]} failed: {result.stderr.decode(errors='replace')[:1000]}",
    )
    return result.stdout


def safe_path(path):
    require(
        isinstance(path, str)
        and path
        and not path.startswith(("/", "-"))
        and "\\" not in path
        and not any(c in path for c in "\r\n\0")
        and all(part not in {".", "..", ""} for part in path.split("/")),
        f"Invalid repository path: {path!r}",
    )
    return path

RUST_TARGETS = {
    "x86_64-unknown-linux-gnu": (
        "ubuntu-latest",
        "linux-x86_64",
        "tar.gz",
        "Linux",
        "x86_64",
    ),
    "x86_64-pc-windows-msvc": (
        "windows-latest",
        "windows-x86_64",
        "zip",
        "Windows",
        "x86_64",
    ),
    "aarch64-pc-windows-msvc": (
        "windows-11-arm",
        "windows-arm64",
        "zip",
        "Windows",
        "aarch64",
    ),
    "aarch64-apple-darwin": (
        "macos-latest",
        "macos-arm64",
        "tar.gz",
        "Darwin",
        "aarch64",
    ),
}


def rust_config(spec):
    targets = spec.get("targets")
    require(
        isinstance(targets, list)
        and targets
        and all(isinstance(t, str) and t in RUST_TARGETS for t in targets)
        and len(set(targets)) == len(targets),
        "Rust distribution requires distinct supported targets",
    )
    for field in ("smoke_args", "stage_command"):
        value = spec.get(field, ["--help"] if field == "smoke_args" else [])
        require(
            isinstance(value, list)
            and all(isinstance(arg, str) and "\0" not in arg for arg in value),
            f"Invalid Rust {field}",
        )
    return {
        "targets": targets,
        "smoke_args": spec.get("smoke_args", ["--help"]),
        "stage_command": spec.get("stage_command", []),
    }


def rust_name(package, tag, target):
    _, suffix, extension, _, _ = RUST_TARGETS[target]
    # Keep SemVer metadata literal while preserving safe custom tag separators.
    return f"{package}-{parse.quote(tag, safe='+')}-{suffix}.{extension}"


def rust_package(git):
    return tomllib.loads((Path(git.root) / "Cargo.toml").read_text(encoding="utf-8"))[
        "package"
    ]["name"]


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rust_archive(archive, stage):
    files = sorted(path for path in stage.rglob("*") if path.is_file())
    require(
        files and not any(path.is_symlink() for path in stage.rglob("*")),
        "Rust staging must contain regular files without symlinks",
    )
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in files:
                bundle.write(path, path.relative_to(stage).as_posix())
    else:
        with tarfile.open(archive, "w:gz") as bundle:
            for path in files:
                bundle.add(path, arcname=path.relative_to(stage).as_posix())


def rust_extract(archive, destination):
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            names = bundle.namelist()
            require(len(set(names)) == len(names), "Duplicate Rust archive members")
            for name in names:
                safe_path(name)
            # ZIP member paths were checked for absolute paths and traversal above.
            bundle.extractall(destination)  # nosec B202
    else:
        with tarfile.open(archive) as bundle:
            members = bundle.getmembers()
            require(
                len({m.name for m in members}) == len(members),
                "Duplicate Rust archive members",
            )
            for member in members:
                safe_path(member.name)
                require(member.isfile(), "Rust archive contains a non-regular file")
            bundle.extractall(destination, filter="data")
            names = [m.name for m in members]
    return names


def rust_smoke(archive, binaries, args):
    with tempfile.TemporaryDirectory() as directory:
        extracted = Path(directory)
        members = rust_extract(archive, extracted)
        require(
            all(name in members for name in binaries),
            "Rust archive is missing executables",
        )
        for name in binaries:
            try:
                # Intentionally smoke-test the verified, extracted release binary.
                result = subprocess.run(  # nosec B603
                    [str(extracted / name), *args],
                    cwd=extracted,
                    capture_output=True,
                    timeout=30,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise PreparationError(
                    f"Rust startup smoke failed: {name}: {exc}"
                ) from exc
            require(result.returncode == 0, f"Rust startup smoke failed: {name}")


def build_rust_distribution(git, plan, release_sha, target, directory):
    spec = rust_config(plan["rust"])
    require(target in spec["targets"], "Rust target is not selected")
    _, _, _, system, architecture = RUST_TARGETS[target]
    machine = {"amd64": "x86_64", "arm64": "aarch64"}.get(
        platform.machine().lower(), platform.machine().lower()
    )
    require(
        platform.system() == system and machine == architecture,
        "Rust distribution requires a native runner for build and startup smoke",
    )
    package = rust_package(git)
    metadata = json.loads(
        run("cargo", "metadata", "--no-deps", "--format-version=1", cwd=git.root)
    )
    entry = next(p for p in metadata["packages"] if p["name"] == package)
    targets = [t for t in entry["targets"] if "bin" in t["kind"]]
    binaries = []
    if targets:
        # The old quality gate created an optional lock before the locked build.
        if not (Path(git.root) / "Cargo.lock").exists():
            run("cargo", "generate-lockfile", cwd=git.root)
        build = run(
            "cargo",
            "build",
            "--release",
            "--locked",
            "--package",
            package,
            "--bins",
            "--target",
            target,
            "--message-format=json",
            cwd=git.root,
        )
        artifacts = [json.loads(line) for line in build.decode().splitlines()]
        binaries = [
            Path(git.root) / a["executable"]
            for a in artifacts
            if a.get("reason") == "compiler-artifact"
            and a.get("package_id") == entry["id"]
            and "bin" in a["target"]["kind"]
            and a.get("executable")
        ]
        suffix = ".exe" if system == "Windows" else ""
        declared = {t["name"] + suffix for t in targets}
        mandatory = {
            t["name"] + suffix for t in targets if not t.get("required-features")
        }
        produced = {p.name for p in binaries}
        # Cargo's package build, not workspace-wide metadata, decides optional bins.
        require(
            mandatory <= produced <= declared
            and len(binaries) == len(produced)
            and all(p.is_file() and p.stat().st_size > 0 for p in binaries),
            "Cargo did not produce all selected Rust executables",
        )
    destination = Path(directory) / target
    destination.mkdir(parents=True, exist_ok=True)
    manifest = {
        "release_sha": release_sha,
        "release_tag": plan["release_tag"],
        "target": target,
        "package": package,
        "binaries": [p.name for p in binaries],
        "archive": None,
        "sha256": None,
        "smoke": "native",
    }
    if binaries:
        archive = destination / rust_name(package, plan["release_tag"], target)
        with tempfile.TemporaryDirectory() as stage_directory:
            stage = Path(stage_directory)
            for binary in binaries:
                shutil.copy2(binary, stage / binary.name)
            if spec["stage_command"]:
                run(
                    *spec["stage_command"],
                    cwd=git.root,
                    env={
                        **os.environ,
                        "RUST_RELEASE_STAGE_DIR": str(stage),
                        "RUST_RELEASE_TARGET": target,
                        "RUST_RELEASE_TAG": plan["release_tag"],
                    },
                )
            rust_archive(archive, stage)
        rust_smoke(archive, manifest["binaries"], spec["smoke_args"])
        digest = file_sha256(archive)
        (destination / (archive.name + ".sha256")).write_bytes(
            f"{digest}  {archive.name}\n".encode()
        )
        manifest.update(archive=archive.name, sha256=digest)
    (destination / "manifest.json").write_bytes(canonical(manifest))


def rust_deliverables(git, plan, release_sha, directory):
    package = rust_package(git)
    deliverables = []
    binary_names = None
    for target in rust_config(plan["rust"])["targets"]:
        root = Path(directory) / ("rust-release-" + target)
        manifest = json.loads((root / "manifest.json").read_text())
        require(
            all(
                manifest.get(key) == value
                for key, value in {
                    "release_sha": release_sha,
                    "release_tag": plan["release_tag"],
                    "target": target,
                    "package": package,
                    "smoke": "native",
                }.items()
            ),
            "Rust artifact identity or native smoke differs from publication plan",
        )
        names = manifest.get("binaries")
        require(
            isinstance(names, list)
            and all(isinstance(n, str) for n in names)
            and len(set(names)) == len(names),
            "Invalid Rust executable manifest",
        )
        for name in names:
            safe_path(name)
            require("/" not in name, "Invalid Rust executable name")
            if "windows" in target:
                require(
                    name.endswith(".exe"), "Windows Rust executable must end in .exe"
                )
        normalized = (
            {n.removesuffix(".exe") for n in names}
            if "windows" in target
            else set(names)
        )
        if binary_names is None:
            binary_names = normalized
        require(
            normalized == binary_names, "Rust executable sets differ between targets"
        )
        if not names:
            require(
                manifest.get("archive") is None and manifest.get("sha256") is None,
                "Library-only Rust artifact must not contain an archive",
            )
            continue
        name = rust_name(package, plan["release_tag"], target)
        require(
            manifest.get("archive") == name,
            "Rust archive name differs from publication plan",
        )
        archive = root / name
        digest = file_sha256(archive)
        require(
            manifest.get("sha256") == digest,
            "Rust archive checksum differs from manifest",
        )
        require(
            (root / (name + ".sha256")).read_text(encoding="utf-8")
            == f"{digest}  {name}\n",
            "Rust checksum sidecar differs from archive",
        )
        with tempfile.TemporaryDirectory() as extracted_directory:
            members = rust_extract(archive, Path(extracted_directory))
            require(
                all(n in members for n in names), "Rust archive is missing executables"
            )
        deliverables.append(archive)
    return deliverables

CONFIGURED_TARGETS = ["x86_64-unknown-linux-gnu", "x86_64-pc-windows-msvc", "aarch64-pc-windows-msvc", "aarch64-apple-darwin"]
PACKAGED_SMOKE = "tests/release_smoke.py"


def configured_spec(root):
    path = root / ".github/release.json"
    spec = {"targets": CONFIGURED_TARGETS}
    if path.is_file():
        policy = json.loads(path.read_text(encoding="utf-8"))
        release_rust = policy.get("publication", {}).get("rust")
        if release_rust is not None:
            spec = rust_config(release_rust)
            require(
                set(spec["targets"]) == set(CONFIGURED_TARGETS),
                "Rust release targets differ from the generated PR matrix; update the Copier answers",
            )
    return spec


def selected_spec(root, target):
    spec = configured_spec(root)
    require(target in spec["targets"], "Rust native PR target is not selected")
    return {**spec, "targets": [target]}


def matrix(root):
    spec = configured_spec(root)
    return [{"target": target, "runner": RUST_TARGETS[target][0]} for target in spec["targets"]]


def verify(root, target, artifacts):
    require(
        (root / "Cargo.lock").is_file(),
        "Commit Cargo.lock before enabling locked native PR checks",
    )
    git = SimpleNamespace(root=str(root))
    commit = run("git", "rev-parse", "HEAD", cwd=root).decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "Could not identify the checked-out commit")
    tag = f"pr-{commit[:12]}"
    if PACKAGED_SMOKE:
        tag = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
    plan = {"release_tag": tag, "rust": selected_spec(root, target)}
    validation_name = f"rust-release-{target}"
    archive_dir = artifacts / (target if PACKAGED_SMOKE else validation_name)
    with tempfile.TemporaryDirectory() as work:
        work_dir = Path(work)
        build_rust_distribution(git, plan, commit, target, work_dir)
        if PACKAGED_SMOKE:
            run(
                sys.executable, "-I", PACKAGED_SMOKE, "--target", target,
                "--output", str(work_dir), "--verify-existing", cwd=root,
            )
        (work_dir / target).rename(work_dir / validation_name)
        rust_deliverables(git, plan, commit, work_dir)
        artifacts.mkdir(parents=True, exist_ok=True)
        shutil.copytree(work_dir / validation_name, archive_dir)


def main():
    try:
        if sys.argv[1:] == ["matrix"]:
            require(PACKAGED_SMOKE, "Native PR matrix output is for packaged validation")
            target_matrix = json.dumps(matrix(Path.cwd()))
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write("matrix=" + target_matrix + "\n")
            return 0
        require(not sys.argv[1:], "Unknown native PR argument")
        verify(
            Path.cwd(),
            os.environ["NATIVE_PR_TARGET"],
            Path(os.environ["NATIVE_PR_ARTIFACT_DIR"]),
        )
    except (PreparationError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"Native PR distribution validation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
