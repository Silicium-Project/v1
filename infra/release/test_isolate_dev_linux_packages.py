"""Unit and packaging tests for isolate-dev-linux-packages.py."""

from __future__ import annotations

import bz2
import gzip
import importlib.util
import lzma
import os
import struct
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

MODULE_PATH = Path(__file__).with_name("isolate-dev-linux-packages.py")


def load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("isolate_dev_linux_packages", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


iso = load_module()


def build_fake_rpm(
    payload: bytes,
    *,
    bad_lead: bool = False,
    bad_sig: bool = False,
    bad_main: bool = False,
    sig_unaligned_size: int = 3,
) -> bytes:
    lead = bytearray(96)
    lead[0:4] = b"NOPE" if bad_lead else b"\xed\xab\xee\xdb"

    sig_magic = b"\x00\x00\x00\x00" if bad_sig else b"\x8e\xad\xe8\x01"
    sig_hdr = sig_magic + b"\x00\x00\x00\x00" + struct.pack(">II", 0, sig_unaligned_size)
    sig_store = b"S" * sig_unaligned_size
    sig_total = len(sig_hdr) + len(sig_store)
    pad = (8 - (sig_total % 8)) % 8

    main_magic = b"\x00\x00\x00\x00" if bad_main else b"\x8e\xad\xe8\x01"
    main_hdr = main_magic + b"\x00\x00\x00\x00" + struct.pack(">II", 0, 4) + b"MAIN"

    return bytes(lead) + sig_hdr + sig_store + (b"\x00" * pad) + main_hdr + payload


def make_cpio_bytes(src_dir: Path, files: list[str]) -> bytes:
    res = subprocess.run(
        ["cpio", "-o", "-H", "newc", "--quiet"],
        input=("\n".join(files) + "\n").encode("utf-8"),
        cwd=src_dir,
        capture_output=True,
        check=True,
    )
    return res.stdout


def test_relocate_tree_moves_binaries_libs_icons_and_desktop(tmp_path: Path) -> None:
    root = tmp_path / "pkg"
    usr_bin = root / "usr/bin"
    usr_bin.mkdir(parents=True)
    for name in ("silicium-desktop", "silicium-daemon", "silicium-node"):
        p = usr_bin / name
        p.write_text(f"bin:{name}\n", encoding="utf-8")
        p.chmod(0o644)

    # Pre-create conflicting targets and symlinks inside bin_dir and launcher
    bin_dir = root / "usr/lib/silicium-dev/bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "silicium-desktop").write_text("stale\n", encoding="utf-8")
    (bin_dir / "existing-dir").mkdir()
    (bin_dir / "existing-dir/old.txt").write_text("old\n", encoding="utf-8")
    (bin_dir / "existing-file").write_text("stale-file\n", encoding="utf-8")
    (usr_bin / "silicium-dev").write_text("stale-launcher\n", encoding="utf-8")

    # Source libs under both Silicium Dev and Silicium
    dev_lib = root / "usr/lib/Silicium Dev"
    (dev_lib / "existing-dir").mkdir(parents=True)
    (dev_lib / "existing-dir/new.txt").write_text("new\n", encoding="utf-8")
    (dev_lib / "existing-file").write_text("new-file\n", encoding="utf-8")
    prod_lib = root / "usr/lib/Silicium"
    prod_lib.mkdir(parents=True)
    (prod_lib / "extra.so").write_text("so\n", encoding="utf-8")

    # Icons
    icon_dir = root / "usr/share/icons/hicolor/128x128/apps"
    icon_dir.mkdir(parents=True)
    (icon_dir / "silicium-desktop.png").write_bytes(b"PNG")

    # .desktop both rewriting existing fields and appending missing fields
    apps_dir = root / "usr/share/applications"
    apps_dir.mkdir(parents=True)
    (apps_dir / "Silicium Dev.desktop").write_text(
        "[Desktop Entry]\nName=Silicium Dev\nExec=silicium-desktop %u\nIcon=silicium-desktop\nMimeType=x-scheme-handler/silicium;\n",
        encoding="utf-8",
    )
    (apps_dir / "silicium-dev.desktop").write_text(
        "[Desktop Entry]\nName=Minimal\n",
        encoding="utf-8",
    )

    iso.relocate_tree(root)

    for name in ("silicium-desktop", "silicium-daemon", "silicium-node"):
        target = bin_dir / name
        assert target.read_text(encoding="utf-8") == f"bin:{name}\n"
        assert target.stat().st_mode & 0o777 == 0o755
        assert not (usr_bin / name).exists()

    assert (bin_dir / "existing-dir/new.txt").read_text(encoding="utf-8") == "new\n"
    assert not (bin_dir / "existing-dir/old.txt").exists()
    assert (bin_dir / "existing-file").read_text(encoding="utf-8") == "new-file\n"
    assert (bin_dir / "extra.so").read_text(encoding="utf-8") == "so\n"
    assert not dev_lib.exists()
    assert not prod_lib.exists()

    launcher = usr_bin / "silicium-dev"
    assert launcher.is_symlink()
    assert os.readlink(launcher) == "../lib/silicium-dev/bin/silicium-desktop"

    assert (icon_dir / "silicium-dev.png").read_bytes() == b"PNG"
    assert not (icon_dir / "silicium-desktop.png").exists()

    assert not (apps_dir / "Silicium Dev.desktop").exists()
    desktop_text = (apps_dir / "silicium-dev.desktop").read_text(encoding="utf-8")
    assert "Exec=silicium-dev %u" in desktop_text
    assert "Icon=silicium-dev" in desktop_text
    assert "MimeType=x-scheme-handler/silicium-dev;" in desktop_text


def test_rewrite_script_refs_and_spec_quote() -> None:
    src = "xdg-desktop-menu install Silicium Dev.desktop silicium-desktop.png"
    assert (
        iso.rewrite_script_refs(src)
        == "xdg-desktop-menu install silicium-dev.desktop silicium-dev.png"
    )
    removal = "APP=/usr/bin/silicium-desktop\nDATA=.local/share/org.silicium.desktop\n"
    isolated = "APP=/usr/bin/silicium-dev\nDATA=.local/share/org.silicium.desktop.dev\n"
    assert iso.rewrite_script_refs(removal) == isolated
    assert iso.rewrite_script_refs(isolated) == isolated
    assert iso.spec_quote('usr/lib/silicium-dev/a"b') == '"/usr/lib/silicium-dev/a\\"b"'


def test_decompress_xz_or_lzma_handles_multi_stream_padding_and_lzma() -> None:
    part1 = lzma.compress(b"hello ")
    part2 = lzma.compress(b"world")
    combined = part1 + b"\x00\x00\x00" + part2 + b"\x00"
    assert iso.decompress_xz_or_lzma(combined) == b"hello world"

    # Trailing non-XZ bytes after valid stream break cleanly
    with_trailing = part1 + b"\x00TRAILING"
    assert iso.decompress_xz_or_lzma(with_trailing) == b"hello "

    # Incomplete / non-terminated filter format hits `if not dec.eof: break`
    raw_lzma = lzma.compress(b"alone", format=lzma.FORMAT_ALONE)
    assert iso.decompress_xz_or_lzma(raw_lzma) == b"alone"

    # Simulate dec.eof == False branch via small monkeypatch on LZMADecompressor
    class FakeDec:
        eof = False
        unused_data = b""

        def decompress(self, data: bytes) -> bytes:
            return b"partial"

    orig = iso.lzma.LZMADecompressor
    iso.lzma.LZMADecompressor = FakeDec  # type: ignore[assignment]
    try:
        assert iso.decompress_xz_or_lzma(b"abc") == b"partial"
    finally:
        iso.lzma.LZMADecompressor = orig  # type: ignore[assignment]


def test_rpm_payload_bytes_all_compressions_and_errors(tmp_path: Path) -> None:
    src = tmp_path / "cpio-src"
    src.mkdir()
    (src / "hello.txt").write_text("cpio-data", encoding="utf-8")
    raw_cpio = make_cpio_bytes(src, ["hello.txt"])

    formats = {
        "xz": lzma.compress(raw_cpio),
        "lzma": lzma.compress(raw_cpio, format=lzma.FORMAT_ALONE),
        "gz": gzip.compress(raw_cpio),
        "bz2": bz2.compress(raw_cpio),
        "zst": subprocess.check_output(["zstd", "-q", "-c"], input=raw_cpio),
        "raw": raw_cpio,
    }
    for name, payload in formats.items():
        rpm_file = tmp_path / f"{name}.rpm"
        rpm_file.write_bytes(build_fake_rpm(payload, sig_unaligned_size=4 if name == "raw" else 3))
        assert iso.rpm_payload_bytes(rpm_file) == raw_cpio

    # Error cases
    bad_lead = tmp_path / "bad_lead.rpm"
    bad_lead.write_bytes(build_fake_rpm(raw_cpio, bad_lead=True))
    with pytest.raises(RuntimeError, match="Not an RPM file"):
        iso.rpm_payload_bytes(bad_lead)

    bad_sig = tmp_path / "bad_sig.rpm"
    bad_sig.write_bytes(build_fake_rpm(raw_cpio, bad_sig=True))
    with pytest.raises(RuntimeError, match="Missing RPM signature header"):
        iso.rpm_payload_bytes(bad_sig)

    bad_main = tmp_path / "bad_main.rpm"
    bad_main.write_bytes(build_fake_rpm(raw_cpio, bad_main=True))
    with pytest.raises(RuntimeError, match="Missing RPM main header"):
        iso.rpm_payload_bytes(bad_main)

    bad_magic = tmp_path / "bad_magic.rpm"
    bad_magic.write_bytes(build_fake_rpm(b"UNKNOWN_MAGIC"))
    with pytest.raises(RuntimeError, match="Unsupported RPM payload compression magic"):
        iso.rpm_payload_bytes(bad_magic)

    not_cpio = tmp_path / "not_cpio.rpm"
    not_cpio.write_bytes(build_fake_rpm(gzip.compress(b"NOT_CPIO")))
    with pytest.raises(RuntimeError, match="Decompressed RPM payload is not a CPIO archive"):
        iso.rpm_payload_bytes(not_cpio)


def test_extract_rpm_payload_bsdtar_and_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "cpio-src"
    src.mkdir()
    (src / "sample.txt").write_text("extracted\n", encoding="utf-8")
    raw_cpio = make_cpio_bytes(src, ["sample.txt"])
    rpm_file = tmp_path / "sample.rpm"
    rpm_file.write_bytes(build_fake_rpm(gzip.compress(raw_cpio)))

    # 1. Pure fallback path when bsdtar is absent
    monkeypatch.setattr(iso.shutil, "which", lambda _cmd: None)
    out1 = tmp_path / "out1"
    out1.mkdir()
    iso.extract_rpm_payload(rpm_file, out1)
    assert (out1 / "sample.txt").read_text(encoding="utf-8") == "extracted\n"

    # 2. bsdtar failing falls back to rpm_payload_bytes + cpio
    monkeypatch.setattr(iso.shutil, "which", lambda _cmd: "/usr/bin/fake-bsdtar")
    real_run = subprocess.run

    def fail_bsdtar(cmd: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        if cmd[0] == "/usr/bin/fake-bsdtar":
            raise subprocess.CalledProcessError(1, cmd)
        return real_run(cmd, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(iso.subprocess, "run", fail_bsdtar)
    out2 = tmp_path / "out2"
    out2.mkdir()
    iso.extract_rpm_payload(rpm_file, out2)
    assert (out2 / "sample.txt").read_text(encoding="utf-8") == "extracted\n"

    # 3. bsdtar succeeding returns early
    calls: list[list[str]] = []

    def ok_bsdtar(cmd: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(iso.subprocess, "run", ok_bsdtar)
    out3 = tmp_path / "out3"
    out3.mkdir()
    iso.extract_rpm_payload(rpm_file, out3)
    assert calls == [["/usr/bin/fake-bsdtar", "-xf", str(rpm_file), "-C", str(out3)]]


def test_main_requires_at_least_one_flag() -> None:
    with pytest.raises(SystemExit):
        iso.main([])


def test_repackage_deb_end_to_end_via_main(tmp_path: Path) -> None:
    for add_installed_size in (True, False):
        work = tmp_path / f"deb-{'with' if add_installed_size else 'without'}-size"
        stage = work / "src"
        (stage / "DEBIAN").mkdir(parents=True)
        (stage / "usr/bin").mkdir(parents=True)
        (stage / "usr/lib/Silicium Dev").mkdir(parents=True)
        (stage / "usr/share/applications").mkdir(parents=True)
        (stage / "usr/share/icons/hicolor/64x64/apps").mkdir(parents=True)

        (stage / "usr/bin/silicium-desktop").write_text("#!/bin/sh\necho desk\n", encoding="utf-8")
        (stage / "usr/bin/silicium-node").write_text("#!/bin/sh\necho node\n", encoding="utf-8")
        (stage / "usr/lib/Silicium Dev/libonnxruntime.so").write_bytes(b"ELF" * 512)
        (stage / "usr/share/icons/hicolor/64x64/apps/silicium-desktop.png").write_bytes(b"PNG")
        (stage / "usr/share/applications/Silicium Dev.desktop").write_text(
            "[Desktop Entry]\nName=Silicium Dev\nExec=silicium-desktop\n",
            encoding="utf-8",
        )

        control_lines = [
            "Package: silicium-dev",
            "Version: 1.1.25",
            "Architecture: amd64",
            "Maintainer: Silicium <dev@example.com>",
        ]
        if add_installed_size:
            control_lines.append("Installed-Size: 99999")
        control_lines.append("Description: Silicium Dev test")
        (stage / "DEBIAN/control").write_text("\n".join(control_lines) + "\n", encoding="utf-8")
        postinst = stage / "DEBIAN/postinst"
        postinst.write_text("#!/bin/sh\necho Silicium Dev.desktop silicium-desktop.png\n", encoding="utf-8")
        postinst.chmod(0o755)
        prerm = stage / "DEBIAN/prerm"
        prerm.write_text("#!/bin/sh\nAPP=/usr/bin/silicium-desktop\n", encoding="utf-8")
        prerm.chmod(0o755)

        src_deb = work / "in.deb"
        dst_deb = work / "out/silicium-dev.deb"
        subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(stage), str(src_deb)], check=True)

        assert iso.main(["--deb", str(src_deb), str(dst_deb)]) == 0
        assert dst_deb.is_file()

        unpacked = work / "unpacked"
        subprocess.run(["dpkg-deb", "-R", str(dst_deb), str(unpacked)], check=True)
        assert (unpacked / "usr/lib/silicium-dev/bin/silicium-desktop").is_file()
        assert (unpacked / "usr/lib/silicium-dev/bin/libonnxruntime.so").is_file()
        assert (unpacked / "usr/bin/silicium-dev").is_symlink()
        assert (unpacked / "usr/share/applications/silicium-dev.desktop").is_file()
        assert not (unpacked / "usr/share/applications/Silicium Dev.desktop").exists()
        assert "silicium-dev.desktop silicium-dev.png" in (unpacked / "DEBIAN/postinst").read_text(
            encoding="utf-8"
        )
        # The removal script is kept, and runs the program of this package.
        assert "APP=/usr/bin/silicium-dev\n" in (unpacked / "DEBIAN/prerm").read_text(encoding="utf-8")
        ctrl = (unpacked / "DEBIAN/control").read_text(encoding="utf-8")
        assert "Installed-Size: 99999" not in ctrl
        assert "Installed-Size:" in ctrl
        md5s = (unpacked / "DEBIAN/md5sums").read_text(encoding="utf-8")
        assert "usr/lib/silicium-dev/bin/silicium-desktop" in md5s


def test_repackage_rpm_end_to_end_and_error_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    topdir = tmp_path / "src-rpmbuild"
    for sub in ("BUILD", "RPMS", "SOURCES", "SPECS", "SRPMS", "BUILDROOT"):
        (topdir / sub).mkdir(parents=True)

    payload_src = tmp_path / "rpm-src-tree"
    (payload_src / "usr/bin").mkdir(parents=True)
    (payload_src / "usr/lib/Silicium Dev/nested").mkdir(parents=True)
    (payload_src / "usr/share/applications").mkdir(parents=True)
    (payload_src / "usr/share/icons/hicolor/32x32/apps").mkdir(parents=True)

    (payload_src / "usr/bin/silicium-desktop").write_text("#!/bin/sh\n", encoding="utf-8")
    (payload_src / "usr/lib/Silicium Dev/nested/mod.so").write_text("SO\n", encoding="utf-8")
    (payload_src / "usr/share/icons/hicolor/32x32/apps/silicium-desktop.png").write_bytes(b"PNG")
    (payload_src / "usr/share/applications/Silicium Dev.desktop").write_text(
        "[Desktop Entry]\nName=Silicium Dev\n",
        encoding="utf-8",
    )

    spec_path = topdir / "SPECS/silicium-dev.spec"
    spec_path.write_text(
        "\n".join(
            [
                "%global _build_id_links none",
                "%global __strip /bin/true",
                "%global __os_install_post %{nil}",
                "AutoReqProv: no",
                "Name: silicium-dev",
                "Version: 1.1.25",
                "Release: 1",
                "Summary: Silicium Dev RPM",
                "License: MIT",
                "URL: https://example.invalid",
                "Requires: bash",
                "",
                "%description",
                "Silicium Dev RPM test",
                "",
                "%install",
                'mkdir -p "%{buildroot}"',
                f'cp -a "{payload_src}/." "%{{buildroot}}/"',
                "",
                "%post",
                "echo Silicium Dev.desktop silicium-desktop.png",
                "",
                "%files",
                "%defattr(-,root,root,-)",
                '"/usr/bin/silicium-desktop"',
                '"/usr/lib/Silicium Dev/nested/mod.so"',
                '"/usr/share/icons/hicolor/32x32/apps/silicium-desktop.png"',
                '"/usr/share/applications/Silicium Dev.desktop"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    subprocess.run(
        ["rpmbuild", "-bb", "--target", "noarch", "--define", f"_topdir {topdir}", str(spec_path)],
        check=True,
    )
    src_rpm = next((topdir / "RPMS").rglob("*.rpm"))
    dst_rpm = tmp_path / "out/silicium-dev.rpm"

    assert iso.main(["--rpm", str(src_rpm), str(dst_rpm)]) == 0
    assert dst_rpm.is_file()

    files = subprocess.check_output(["rpm", "-qpl", str(dst_rpm)], text=True).splitlines()
    assert "/usr/lib/silicium-dev/bin/silicium-desktop" in files
    assert "/usr/lib/silicium-dev/bin/nested/mod.so" in files
    assert "/usr/bin/silicium-dev" in files
    assert "/usr/share/applications/silicium-dev.desktop" in files
    assert "/usr/share/icons/hicolor/32x32/apps/silicium-dev.png" in files
    assert "/usr/bin/silicium-desktop" not in files

    scripts = subprocess.check_output(["rpm", "-qp", "--scripts", str(dst_rpm)], text=True)
    assert "silicium-dev.desktop silicium-dev.png" in scripts
    reqs = subprocess.check_output(["rpm", "-qp", "--requires", str(dst_rpm)], text=True)
    assert "bash" in reqs

    # Cover `(none)` license fallback and unexpected built RPM count branch
    orig_query = iso.rpm_query

    def none_license_query(rpm_path: Path, fmt: str) -> str:
        if fmt == "%{LICENSE}":
            return "(none)\n"
        return orig_query(rpm_path, fmt)

    monkeypatch.setattr(iso, "rpm_query", none_license_query)
    orig_glob = Path.rglob

    def empty_rpms(self: Path, pattern: str):
        if self.name == "RPMS" and pattern == "*.rpm":
            return iter(())
        return orig_glob(self, pattern)

    monkeypatch.setattr(Path, "rglob", empty_rpms)
    with pytest.raises(RuntimeError, match="Expected 1 built RPM"):
        iso.repackage_rpm(src_rpm, tmp_path / "fail.rpm")
