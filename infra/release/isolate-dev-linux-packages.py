#!/usr/bin/env python3
"""Relocate files inside `silicium-dev` .deb and .rpm packages so they never collide with `silicium`."""

from __future__ import annotations

import argparse
import bz2
import gzip
import hashlib
import lzma
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

BIN_REL = Path("usr/lib/silicium-dev/bin")
APP_ICON_NAME = "silicium-dev"
BINARIES = ("silicium-desktop", "silicium-daemon", "silicium-node")
LIB_SOURCE_DIRS = (Path("usr/lib/Silicium Dev"), Path("usr/lib/Silicium"))


def relocate_tree(root: Path) -> None:
    bin_dir = root / BIN_REL
    bin_dir.mkdir(parents=True, exist_ok=True)

    usr_bin = root / "usr/bin"
    usr_bin.mkdir(parents=True, exist_ok=True)
    for name in BINARIES:
        src = usr_bin / name
        if src.is_file() or src.is_symlink():
            dst = bin_dir / name
            if dst.exists() or dst.is_symlink():
                dst.unlink()
            shutil.move(str(src), str(dst))
            dst.chmod(0o755)

    for rel_lib in LIB_SOURCE_DIRS:
        lib_dir = root / rel_lib
        if not lib_dir.is_dir():
            continue
        for item in sorted(lib_dir.iterdir()):
            dst = bin_dir / item.name
            if dst.exists() or dst.is_symlink():
                if dst.is_dir() and not dst.is_symlink():
                    shutil.rmtree(dst)
                else:
                    dst.unlink()
            shutil.move(str(item), str(dst))
        shutil.rmtree(lib_dir, ignore_errors=True)

    launcher = usr_bin / "silicium-dev"
    if launcher.exists() or launcher.is_symlink():
        launcher.unlink()
    launcher.symlink_to("../lib/silicium-dev/bin/silicium-desktop")

    icons_root = root / "usr/share/icons"
    if icons_root.is_dir():
        for icon in sorted(icons_root.rglob("silicium-desktop.png")):
            icon.rename(icon.with_name(f"{APP_ICON_NAME}.png"))

    apps_dir = root / "usr/share/applications"
    if apps_dir.is_dir():
        desktop_files = sorted(apps_dir.glob("*.desktop"))
        target_desktop = apps_dir / "silicium-dev.desktop"
        for src in desktop_files:
            content = src.read_text(encoding="utf-8")
            lines = []
            saw_exec = False
            saw_icon = False
            saw_mime = False
            for line in content.splitlines():
                if line.startswith("Exec="):
                    lines.append("Exec=silicium-dev %u")
                    saw_exec = True
                elif line.startswith("Icon="):
                    lines.append(f"Icon={APP_ICON_NAME}")
                    saw_icon = True
                elif line.startswith("MimeType="):
                    lines.append("MimeType=x-scheme-handler/silicium-dev;")
                    saw_mime = True
                else:
                    lines.append(line)
            if not saw_exec:
                lines.append("Exec=silicium-dev %u")
            if not saw_icon:
                lines.append(f"Icon={APP_ICON_NAME}")
            if not saw_mime:
                lines.append("MimeType=x-scheme-handler/silicium-dev;")
            target_desktop.write_text("\n".join(lines) + "\n", encoding="utf-8")
            if src != target_desktop:
                src.unlink()


def rewrite_script_refs(text: str) -> str:
    text = text.replace("Silicium Dev.desktop", "silicium-dev.desktop")
    # The removal script runs the program of its own package, on its own data, never those of the other
    # environment.
    text = text.replace("/usr/bin/silicium-desktop", "/usr/bin/silicium-dev")
    text = re.sub(r"(?m)^(DATA=\S*/org\.silicium\.desktop)$", r"\1.dev", text)
    text = text.replace("silicium-desktop.png", f"{APP_ICON_NAME}.png")
    return text


def repackage_deb(src_deb: Path, dst_deb: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="silicium-deb-") as tmp:
        stage = Path(tmp) / "pkg"
        subprocess.run(["dpkg-deb", "-R", str(src_deb), str(stage)], check=True)
        relocate_tree(stage)

        debian = stage / "DEBIAN"
        for script_name in ("postinst", "postrm", "preinst", "prerm"):
            script = debian / script_name
            if script.is_file():
                script.write_text(
                    rewrite_script_refs(script.read_text(encoding="utf-8")),
                    encoding="utf-8",
                )

        md5_lines = []
        total_kb = 0
        usr_root = stage / "usr"
        for path in sorted(usr_root.rglob("*")):
            if path.is_symlink() or path.is_dir():
                continue
            total_kb += max(1, (path.stat().st_size + 1023) // 1024)
            digest = hashlib.md5(path.read_bytes()).hexdigest()
            rel = path.relative_to(stage).as_posix()
            md5_lines.append(f"{digest}  {rel}")
        (debian / "md5sums").write_text("\n".join(md5_lines) + "\n", encoding="utf-8")

        control = debian / "control"
        if control.is_file():
            ctrl_lines = []
            replaced_size = False
            for line in control.read_text(encoding="utf-8").splitlines():
                if line.startswith("Installed-Size:"):
                    ctrl_lines.append(f"Installed-Size: {total_kb}")
                    replaced_size = True
                else:
                    ctrl_lines.append(line)
            if not replaced_size:
                ctrl_lines.append(f"Installed-Size: {total_kb}")
            control.write_text("\n".join(ctrl_lines) + "\n", encoding="utf-8")

        dst_deb.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "-b", str(stage), str(dst_deb)],
            check=True,
        )


def rpm_query(rpm_path: Path, fmt: str) -> str:
    return subprocess.check_output(
        ["rpm", "-qp", "--queryformat", fmt, str(rpm_path)],
        text=True,
    )


def rpm_scriptlet(rpm_path: Path, tag: str) -> str | None:
    out = rpm_query(rpm_path, f"%{{{tag}}}")
    stripped = out.strip()
    if not stripped or stripped == "(none)":
        return None
    return rewrite_script_refs(out)


def spec_quote(rel_posix: str) -> str:
    escaped = rel_posix.replace('"', '\\"')
    return f'"/{escaped}"'


def decompress_xz_or_lzma(blob: bytes) -> bytes:
    chunks: list[bytes] = []
    pos = 0
    while pos < len(blob):
        dec = lzma.LZMADecompressor()
        chunks.append(dec.decompress(blob[pos:]))
        if not dec.eof:
            break
        pos = len(blob) - len(dec.unused_data)
        while pos < len(blob) and blob[pos : pos + 1] == b"\x00":
            pos += 1
        if pos < len(blob) and not (
            blob[pos:].startswith(b"\xfd7zXZ\x00")
            or blob[pos : pos + 3] == b"\x5d\x00\x00"
        ):
            break
    return b"".join(chunks)


def rpm_payload_bytes(rpm_path: Path) -> bytes:
    data = rpm_path.read_bytes()
    if data[:4] != b"\xed\xab\xee\xdb":
        raise RuntimeError(f"Not an RPM file: {rpm_path}")
    pos = 96
    # Signature header (padded to 8-byte boundary)
    if data[pos : pos + 4] != b"\x8e\xad\xe8\x01":
        raise RuntimeError("Missing RPM signature header")
    nindex, hsize = struct.unpack(">II", data[pos + 8 : pos + 16])
    pos += 16 + nindex * 16 + hsize
    rem = pos % 8
    if rem:
        pos += 8 - rem
    # Main header (unpadded)
    if data[pos : pos + 4] != b"\x8e\xad\xe8\x01":
        raise RuntimeError("Missing RPM main header")
    nindex, hsize = struct.unpack(">II", data[pos + 8 : pos + 16])
    pos += 16 + nindex * 16 + hsize
    payload = data[pos:]
    if payload.startswith(b"\xfd7zXZ\x00") or payload[:3] == b"\x5d\x00\x00":
        cpio_bytes = decompress_xz_or_lzma(payload)
    elif payload.startswith(b"\x1f\x8b"):
        cpio_bytes = gzip.decompress(payload)
    elif payload.startswith(b"BZh"):
        cpio_bytes = bz2.decompress(payload)
    elif payload.startswith(b"\x28\xb5\x2f\xfd"):
        cpio_bytes = subprocess.check_output(["zstd", "-dc"], input=payload)
    elif payload.startswith(b"07070"):
        cpio_bytes = payload
    else:
        raise RuntimeError(f"Unsupported RPM payload compression magic: {payload[:8]!r}")
    if not cpio_bytes.startswith(b"07070"):
        raise RuntimeError("Decompressed RPM payload is not a CPIO archive")
    return cpio_bytes


def extract_rpm_payload(src_rpm: Path, dest_dir: Path) -> None:
    bsdtar = shutil.which("bsdtar")
    if bsdtar:
        try:
            subprocess.run([bsdtar, "-xf", str(src_rpm), "-C", str(dest_dir)], check=True)
            return
        except subprocess.CalledProcessError:
            pass
    cpio_bytes = rpm_payload_bytes(src_rpm)
    subprocess.run(
        ["cpio", "-idmu", "--quiet"],
        input=cpio_bytes,
        cwd=dest_dir,
        check=True,
    )


def repackage_rpm(src_rpm: Path, dst_rpm: Path) -> None:
    name = rpm_query(src_rpm, "%{NAME}").strip()
    version = rpm_query(src_rpm, "%{VERSION}").strip()
    release = rpm_query(src_rpm, "%{RELEASE}").strip()
    summary = rpm_query(src_rpm, "%{SUMMARY}").strip() or "Silicium Dev"
    license_tag = rpm_query(src_rpm, "%{LICENSE}").strip()
    if not license_tag or license_tag == "(none)":
        license_tag = "Proprietary"
    url = rpm_query(src_rpm, "%{URL}").strip()
    arch = rpm_query(src_rpm, "%{ARCH}").strip() or "x86_64"
    description = rpm_query(src_rpm, "%{DESCRIPTION}").rstrip()

    reqs_raw = subprocess.check_output(
        ["rpm", "-qp", "--requires", str(src_rpm)], text=True
    )
    requires = []
    for line in reqs_raw.splitlines():
        line = line.strip()
        if not line or line.startswith("rpmlib("):
            continue
        requires.append(line)

    with tempfile.TemporaryDirectory(prefix="silicium-rpm-") as tmp:
        tmp_path = Path(tmp)
        payload = tmp_path / "payload"
        payload.mkdir()

        extract_rpm_payload(src_rpm, payload)

        relocate_tree(payload)

        topdir = tmp_path / "rpmbuild"
        for sub in ("BUILD", "RPMS", "SOURCES", "SPECS", "SRPMS", "BUILDROOT"):
            (topdir / sub).mkdir(parents=True, exist_ok=True)

        files_entries: list[str] = []
        owned_dirs = {
            Path("usr/lib/silicium-dev"),
            Path("usr/lib/silicium-dev/bin"),
        }
        for d in sorted(owned_dirs):
            if (payload / d).is_dir():
                files_entries.append(f"%dir {spec_quote(d.as_posix())}")

        for path in sorted((payload / "usr").rglob("*")):
            rel = path.relative_to(payload)
            if path.is_symlink() or not path.is_dir():
                files_entries.append(spec_quote(rel.as_posix()))
            elif (payload / rel).is_dir() and rel not in owned_dirs:
                # Only own custom parent dirs if inside usr/lib/silicium-dev
                if str(rel).startswith("usr/lib/silicium-dev/"):
                    files_entries.append(f"%dir {spec_quote(rel.as_posix())}")

        spec_lines = [
            "%global _build_id_links none",
            "%global __strip /bin/true",
            "%global __os_install_post %{nil}",
            "AutoReqProv: no",
            f"Name: {name}",
            f"Version: {version}",
            f"Release: {release}",
            f"Summary: {summary}",
            f"License: {license_tag}",
        ]
        if url and url != "(none)":
            spec_lines.append(f"URL: {url}")
        for req in requires:
            spec_lines.append(f"Requires: {req}")
        spec_lines.extend(
            [
                "",
                "%description",
                description or summary,
                "",
                "%install",
                'mkdir -p "%{buildroot}"',
                f'cp -a "{payload}/." "%{{buildroot}}/"',
                "",
            ]
        )

        for tag, section in (
            ("PREIN", "%pre"),
            ("POSTIN", "%post"),
            ("PREUN", "%preun"),
            ("POSTUN", "%postun"),
        ):
            body = rpm_scriptlet(src_rpm, tag)
            if body:
                spec_lines.extend([section, body.rstrip(), ""])

        spec_lines.extend(["%files", "%defattr(-,root,root,-)", *files_entries, ""])
        spec_path = topdir / "SPECS" / f"{name}.spec"
        spec_path.write_text("\n".join(spec_lines), encoding="utf-8")

        subprocess.run(
            [
                "rpmbuild",
                "-bb",
                "--target",
                arch,
                "--define",
                f"_topdir {topdir}",
                str(spec_path),
            ],
            check=True,
        )
        built = list((topdir / "RPMS").rglob("*.rpm"))
        if len(built) != 1:
            raise RuntimeError(f"Expected 1 built RPM, found {built}")
        dst_rpm.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built[0], dst_rpm)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--deb", nargs=2, metavar=("IN_DEB", "OUT_DEB"))
    parser.add_argument("--rpm", nargs=2, metavar=("IN_RPM", "OUT_RPM"))
    args = parser.parse_args(argv)
    if not args.deb and not args.rpm:
        parser.error("Provide --deb and/or --rpm")
    if args.deb:
        repackage_deb(Path(args.deb[0]), Path(args.deb[1]))
    if args.rpm:
        repackage_rpm(Path(args.rpm[0]), Path(args.rpm[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
