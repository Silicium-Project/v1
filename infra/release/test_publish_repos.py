"""Sandbox tests for publish-repos.sh and publish-update-manifest.sh."""

from __future__ import annotations

import gzip
import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

RELEASE_DIR = Path(__file__).resolve().parent
PUBLISH_REPOS = RELEASE_DIR / "publish-repos.sh"
PUBLISH_MANIFEST = RELEASE_DIR / "publish-update-manifest.sh"


def make_exe(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def setup_gpg(home: Path) -> str:
    home.mkdir(parents=True, exist_ok=True)
    home.chmod(0o700)
    env = {**os.environ, "GNUPGHOME": str(home)}
    subprocess.run(
        [
            "gpg",
            "--batch",
            "--passphrase",
            "",
            "--quick-generate-key",
            "Silicium Test Signing <test@example.invalid>",
            "ed25519",
            "sign",
            "1d",
        ],
        env=env,
        check=True,
        capture_output=True,
    )
    out = subprocess.check_output(
        ["gpg", "--batch", "--with-colons", "--list-secret-keys"],
        env=env,
        text=True,
    )
    for line in out.splitlines():
        if line.startswith("fpr:"):
            return line.split(":")[9]
    raise AssertionError("GPG fingerprint not found")


def build_tiny_deb(path: Path, pkg: str, version: str) -> None:
    stage = path.parent / f"stage-{pkg}-{version}"
    (stage / "DEBIAN").mkdir(parents=True, exist_ok=True)
    (stage / "usr/bin").mkdir(parents=True, exist_ok=True)
    (stage / f"usr/bin/{pkg}").write_text("hi\n", encoding="utf-8")
    (stage / "DEBIAN/control").write_text(
        f"Package: {pkg}\nVersion: {version}\nArchitecture: amd64\nMaintainer: test\nDescription: test pkg\n",
        encoding="utf-8",
    )
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(stage), str(path)], check=True)


def build_tiny_rpm(path: Path, pkg: str, version: str) -> None:
    top = path.parent / f"rpmbuild-{pkg}-{version}"
    for sub in ("BUILD", "RPMS", "SOURCES", "SPECS", "SRPMS", "BUILDROOT"):
        (top / sub).mkdir(parents=True, exist_ok=True)
    spec = top / "SPECS" / f"{pkg}.spec"
    spec.write_text(
        "\n".join(
            [
                "%global _build_id_links none",
                "%global __os_install_post %{nil}",
                "AutoReqProv: no",
                f"Name: {pkg}",
                f"Version: {version}",
                "Release: 1",
                "Summary: test rpm",
                "License: MIT",
                "%description",
                "test rpm",
                "%install",
                f'mkdir -p "%{{buildroot}}/usr/bin" && echo hi > "%{{buildroot}}/usr/bin/{pkg}"',
                "%files",
                f'"/usr/bin/{pkg}"',
                "",
            ]
        ),
        encoding="utf-8",
    )
    subprocess.run(
        ["rpmbuild", "-bb", "--target", "x86_64", "--define", f"_topdir {top}", str(spec)],
        check=True,
        capture_output=True,
    )
    built = next((top / "RPMS").rglob("*.rpm"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(built.read_bytes())


def install_fake_repo_tools(bin_dir: Path, server_download: Path, captured_tar: Path) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    make_exe(
        bin_dir / "ssh",
        f"""#!/usr/bin/env python3
import sys, tarfile
cmd = sys.argv[-1]
if "repos-get" in cmd:
    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as tf:
        for sub in ("dnf/Packages", "apt/pool"):
            p = {str(server_download)!r} + "/" + sub
            import os
            if os.path.exists(p):
                tf.add(p, arcname=sub)
elif "repos" in cmd:
    data = sys.stdin.buffer.read()
    with open({str(captured_tar)!r}, "wb") as f:
        f.write(data)
""",
    )
    make_exe(
        bin_dir / "createrepo_c",
        """#!/usr/bin/env python3
import gzip, pathlib, subprocess, sys
dnf_dir = pathlib.Path(sys.argv[-1])
repodata = dnf_dir / "repodata"
repodata.mkdir(parents=True, exist_ok=True)
pkgs = sorted((dnf_dir / "Packages").glob("*.rpm"))
entries = []
for p in pkgs:
    name = subprocess.check_output(["rpm", "-qp", "--queryformat", "%{NAME}", str(p)], text=True).strip()
    ver = subprocess.check_output(["rpm", "-qp", "--queryformat", "%{VERSION}", str(p)], text=True).strip()
    entries.append(f'<package type="rpm"><name>{name}</name><version epoch="0" ver="{ver}" rel="1"/></package>')
primary = "<metadata>" + "".join(entries) + "</metadata>"
(repodata / "abc-primary.xml.gz").write_bytes(gzip.compress(primary.encode()))
(repodata / "repomd.xml").write_text("<repomd><data type='primary'/></repomd>\\n", encoding="utf-8")
""",
    )
    make_exe(
        bin_dir / "apt-ftparchive",
        """#!/usr/bin/env python3
import pathlib, subprocess, sys
args = sys.argv[1:]
opts = {}
i = 0
while i < len(args):
    if args[i] == "-o" and i + 1 < len(args):
        k, v = args[i + 1].split("=", 1)
        opts[k] = v
        i += 2
    else:
        break
cmd = args[i]
target = pathlib.Path(args[i + 1])
if cmd == "packages":
    for deb in sorted(target.rglob("*.deb")):
        pkg = subprocess.check_output(["dpkg-deb", "-f", str(deb), "Package"], text=True).strip()
        ver = subprocess.check_output(["dpkg-deb", "-f", str(deb), "Version"], text=True).strip()
        rel = deb.as_posix()
        print(f"Package: {pkg}\\nVersion: {ver}\\nArchitecture: amd64\\nFilename: {rel}\\n")
elif cmd == "release":
    for key, hdr in [
        ("APT::FTPArchive::Release::Origin", "Origin"),
        ("APT::FTPArchive::Release::Label", "Label"),
        ("APT::FTPArchive::Release::Suite", "Suite"),
        ("APT::FTPArchive::Release::Codename", "Codename"),
        ("APT::FTPArchive::Release::Architectures", "Architectures"),
        ("APT::FTPArchive::Release::Components", "Components"),
    ]:
        if key in opts:
            print(f"{hdr}: {opts[key]}")
    print("SHA256:")
    for p in sorted(target.rglob("*")):
        if p.is_file():
            import hashlib
            rel = p.relative_to(target).as_posix()
            data = p.read_bytes()
            print(f" {hashlib.sha256(data).hexdigest()} {len(data):16d} {rel}")
""",
    )


@pytest.mark.parametrize(
    ("channel", "expected_pkg", "stale_pkg", "repo_file", "base_url", "pkg_file", "deb_file"),
    [
        (
            "dev",
            "silicium-dev",
            "silicium",
            "silicium-dev.repo",
            "https://dev.siliciumlabs.org/download/dnf/",
            "silicium-dev-1.1.25-1.x86_64.rpm",
            "silicium-dev_1.1.25_amd64.deb",
        ),
        (
            "prod",
            "silicium",
            "silicium-dev",
            "silicium.repo",
            "https://siliciumlabs.org/download/dnf/",
            "Silicium-1.1.25-1.x86_64.rpm",
            "Silicium_1.1.25_amd64.deb",
        ),
    ],
)
def test_publish_repos_purges_cross_channel_and_emits_valid_metadata(
    tmp_path: Path,
    channel: str,
    expected_pkg: str,
    stale_pkg: str,
    repo_file: str,
    base_url: str,
    pkg_file: str,
    deb_file: str,
) -> None:
    gnupg = tmp_path / "gnupg"
    fpr = setup_gpg(gnupg)

    server_dl = tmp_path / "server-download"
    (server_dl / "dnf/Packages").mkdir(parents=True)
    (server_dl / f"apt/pool/main/s/{stale_pkg}").mkdir(parents=True)
    # Cross-channel stale packages on server must be stripped
    build_tiny_rpm(server_dl / f"dnf/Packages/{stale_pkg}-1.1.24-1.x86_64.rpm", stale_pkg, "1.1.24")
    build_tiny_deb(server_dl / f"apt/pool/main/s/{stale_pkg}/{stale_pkg}_1.1.24_amd64.deb", stale_pkg, "1.1.24")

    new_pkgs = tmp_path / "new-pkgs"
    new_pkgs.mkdir()
    build_tiny_rpm(new_pkgs / pkg_file, expected_pkg, "1.1.25")
    build_tiny_deb(new_pkgs / deb_file, expected_pkg, "1.1.25")

    update_dir = tmp_path / "update-out"
    subprocess.run(
        ["bash", str(PUBLISH_MANIFEST), "1.1.25", channel, str(update_dir), str(new_pkgs)],
        env={**os.environ, "GNUPGHOME": str(gnupg), "RELEASE_KEY_FPR": fpr},
        check=True,
    )
    manifest = json.loads((update_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "1.1.25"
    assert manifest["channel"] == channel
    assert len(manifest["files"]) == 2

    bin_dir = tmp_path / "fake-bin"
    captured = tmp_path / "uploaded.tar"
    install_fake_repo_tools(bin_dir, server_dl, captured)

    key_file = tmp_path / "ssh.key"
    known_file = tmp_path / "known"
    key_file.write_text("dummy\n", encoding="utf-8")
    known_file.write_text("dummy\n", encoding="utf-8")

    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "GNUPGHOME": str(gnupg),
        "SIL_ENV": channel,
        "RELEASE_KEY_FPR": fpr,
        "SIL_SSH_KEY": str(key_file),
        "SIL_SSH_KNOWN_HOSTS": str(known_file),
        "UPDATE_DIR": str(update_dir),
    }
    subprocess.run(["bash", str(PUBLISH_REPOS), "u@h", str(new_pkgs)], env=env, check=True)

    extracted = tmp_path / "extracted"
    extracted.mkdir()
    subprocess.run(["tar", "-C", str(extracted), "-xf", str(captured)], check=True)

    repo_cfg = (extracted / repo_file).read_text(encoding="utf-8")
    assert f"[{expected_pkg}]" in repo_cfg
    assert "metadata_expire=300" in repo_cfg
    assert f"baseurl={base_url}" in repo_cfg

    release_path = extracted / "apt/dists/stable/Release"
    assert (release_path.stat().st_mode & 0o444) == 0o444
    release = release_path.read_text(encoding="utf-8")
    assert "Suite: stable" in release
    assert "Codename: stable" in release
    assert "Architectures: amd64" in release
    assert "Components: main" in release
    assert " Release\n" not in release

    packages_txt = (extracted / "apt/dists/stable/main/binary-amd64/Packages").read_text(encoding="utf-8")
    assert f"Package: {expected_pkg}\n" in packages_txt
    assert f"Package: {stale_pkg}\n" not in packages_txt

    primary = gzip.decompress(next((extracted / "dnf/repodata").glob("*-primary.xml.gz")).read_bytes()).decode()
    assert f"<name>{expected_pkg}</name>" in primary
    assert f"<name>{stale_pkg}</name>" not in primary


@pytest.mark.parametrize(
    ("channel", "kind", "expected_msg"),
    [
        ("dev", "rpm", "refus RPM inter-canal"),
        ("prod", "deb", "refus DEB inter-canal"),
    ],
)
def test_publish_repos_rejects_cross_channel_artifact(
    tmp_path: Path, channel: str, kind: str, expected_msg: str
) -> None:
    gnupg = tmp_path / "gnupg"
    fpr = setup_gpg(gnupg)
    server_dl = tmp_path / "server-download"
    server_dl.mkdir()
    new_pkgs = tmp_path / "bad-pkgs"
    new_pkgs.mkdir()
    if kind == "rpm":
        build_tiny_rpm(new_pkgs / "Silicium-1.1.24-1.x86_64.rpm", "silicium", "1.1.24")
    else:
        build_tiny_deb(new_pkgs / "silicium-dev_1.1.24_amd64.deb", "silicium-dev", "1.1.24")

    bin_dir = tmp_path / "fake-bin"
    install_fake_repo_tools(bin_dir, server_dl, tmp_path / "unused.tar")
    key_file = tmp_path / "ssh.key"
    known_file = tmp_path / "known"
    key_file.write_text("dummy\n", encoding="utf-8")
    known_file.write_text("dummy\n", encoding="utf-8")

    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "GNUPGHOME": str(gnupg),
        "SIL_ENV": channel,
        "RELEASE_KEY_FPR": fpr,
        "SIL_SSH_KEY": str(key_file),
        "SIL_SSH_KNOWN_HOSTS": str(known_file),
    }
    res = subprocess.run(
        ["bash", str(PUBLISH_REPOS), "u@h", str(new_pkgs)],
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert expected_msg in res.stderr
