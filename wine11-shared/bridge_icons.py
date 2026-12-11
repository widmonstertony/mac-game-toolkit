#!/usr/bin/env python3
"""Build bridge icons from the matching local YYB record or Windows program."""

from __future__ import annotations

import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import tempfile


def executable_icon(path: Path) -> bytes:
    with path.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as pe:
        def unpack(fmt, offset):
            if offset < 0:
                raise ValueError("Invalid PE offset")
            return struct.unpack_from("<" + fmt, pe, offset)

        if pe[:2] != b"MZ":
            raise ValueError("Not a Windows executable")
        header, = unpack("I", 0x3C)
        if pe[header:header + 4] != b"PE\0\0":
            raise ValueError("Invalid PE signature")
        sections, = unpack("H", header + 6)
        optional_size, = unpack("H", header + 20)
        optional = header + 24
        magic, = unpack("H", optional)
        directory_offset = {0x10B: 96, 0x20B: 112}.get(magic)
        if directory_offset is None or optional_size < directory_offset + 24:
            raise ValueError("PE has no resource directory")
        resource_rva, resource_size = unpack("II", optional + directory_offset + 16)
        section_table = [
            unpack("III", optional + optional_size + index * 40 + 12)
            for index in range(sections)
        ]

        def offset_for(rva, size):
            for address, raw_size, raw_offset in section_table:
                if address <= rva and rva - address + size <= raw_size:
                    start = raw_offset + rva - address
                    if start + size <= len(pe):
                        return start
            raise ValueError("PE resource is outside the file")

        base = offset_for(resource_rva, resource_size)

        def entries(directory):
            rel = directory & 0x7FFFFFFF
            if not directory & 0x80000000 or rel + 16 > resource_size:
                raise ValueError("Invalid PE resource directory")
            named, numbered = unpack("HH", base + rel + 12)
            count = named + numbered
            if rel + 16 + count * 8 > resource_size:
                raise ValueError("Truncated PE resource directory")
            return dict(unpack("II", base + rel + 16 + i * 8) for i in range(count))

        def payload(node):
            language = entries(node)
            if not language:
                raise ValueError("PE icon resource has no language data")
            rel = language[min(language)]
            if rel + 16 > resource_size:
                raise ValueError("Invalid PE resource payload")
            rva, size = unpack("II", base + rel)
            start = offset_for(rva, size)
            return pe[start:start + size]

        root = entries(0x80000000)
        if 3 not in root or 14 not in root:
            raise ValueError("Executable has no icon resources")
        icons = entries(root[3])  # RT_ICON
        groups = entries(root[14])  # RT_GROUP_ICON
        for group_id in sorted(groups):
            group = payload(groups[group_id])
            if len(group) < 6:
                continue
            reserved, kind, count = struct.unpack_from("<HHH", group)
            if reserved or kind != 1 or not count or len(group) < 6 + count * 14:
                continue
            images = [struct.unpack_from("<BBBBHHIH", group, 6 + i * 14) for i in range(count)]
            images = [image for image in images if image[-1] in icons]
            if not images:
                continue
            best = max(images, key=lambda item: ((item[0] or 256) * (item[1] or 256), item[5]))
            data = payload(icons[best[-1]])
            header = struct.pack("<HHHBBBBHHII", 0, 1, 1, *best[:6], len(data), 22)
            return header + data
    raise ValueError(f"No usable icon found in {path.name}")


def build_icon(db: Path, native_package: str, executable: Path, output: Path,
               fallback_package: str = "") -> None:
    database = json.loads(db.read_text(encoding="utf-8"))
    candidates = (database.get(package, {}).get("icon_path") for package in (native_package, fallback_package))
    source = next((Path(icon) for icon in candidates if icon and Path(icon).is_file()), None)
    with tempfile.TemporaryDirectory() as directory:
        temporary = Path(directory)
        if source is None or not source.is_file():
            source = temporary / "source.ico"
            source.write_bytes(executable_icon(executable))
        subprocess.run(
            ["/usr/bin/sips", "-s", "format", "png", "-z", "256", "256",
             str(source), "--out", str(output)],
            check=True, stdout=subprocess.DEVNULL,
        )


def publish_icon(png: Path, directory: Path) -> Path:
    data = png.read_bytes()
    digest = hashlib.sha256(data).hexdigest()[:16]
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / f"bridge-icon-{digest}.png"
    if not output.exists():
        with tempfile.NamedTemporaryFile(dir=directory) as staged:
            staged.write(data)
            staged.flush()
            Path(staged.name).chmod(0o644)
            try:
                os.link(staged.name, output)
            except FileExistsError:
                pass
    return output


def app_icon(png: Path, output: Path) -> None:
    with tempfile.TemporaryDirectory() as directory:
        iconset = Path(directory) / "Bridge.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                name = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "")
                pixels = str(size * scale)
                subprocess.run(
                    ["/usr/bin/sips", "-z", pixels, pixels, str(png),
                     "--out", str(iconset / f"{name}.png")],
                    check=True, stdout=subprocess.DEVNULL,
                )
        subprocess.run(
            ["/usr/bin/iconutil", "--convert", "icns", "--output", str(output), str(iconset)],
            check=True,
        )


def refresh_mirror(app: Path, package: str, png: Path, icns: Path, display_name: str = "",
                   *, public: bool = True) -> None:
    """Refresh only a generated YYB shortcut for this bridge."""
    if not app.is_dir():
        return
    info_path = app / "Contents/Info.plist"
    original = info_path.read_bytes()
    info = plistlib.loads(original)
    if (info.get("YYBPackageName") != package
            or info.get("CFBundleIdentifier") != f"com.tencent.yybmac.app.{package}"):
        raise ValueError(f"Unexpected YYB shortcut identity: {app}")
    signature = subprocess.run(
        ["/usr/bin/codesign", "-d", "-v", str(app)], check=True, capture_output=True,
    )
    if b"Signature=adhoc" not in signature.stderr:
        raise ValueError(f"Expected an ad-hoc generated shortcut: {app}")
    icon_name = png.with_suffix(".icns").name
    resources = app / "Contents/Resources"
    destination = resources / icon_name
    changes = {info_path: original}
    updates = {}
    if display_name:
        names = {"CFBundleDisplayName": display_name, "CFBundleName": display_name}
        info.update(names)
        for strings in resources.glob("*.lproj/InfoPlist.strings"):
            data = strings.read_bytes()
            localized = plistlib.loads(data)
            if any(localized.get(key) != value for key, value in names.items()):
                localized.update(names)
                changes[strings] = data
                updates[strings] = plistlib.dumps(localized)
    info.update(YYBIconUrl=str(png), CFBundleIconFile=icon_name)
    fmt = plistlib.FMT_BINARY if original.startswith(b"bplist") else plistlib.FMT_XML
    updated_info = plistlib.dumps(info, fmt=fmt)
    icon_changed = not destination.is_file() or destination.read_bytes() != icns.read_bytes()
    if updates or original != updated_info or icon_changed:
        previous_icon = destination.read_bytes() if icon_changed and destination.is_file() else None
        sign = ["/usr/bin/codesign", "--force", "--sign", "-", "--preserve-metadata=entitlements,flags", str(app)]
        try:
            if icon_changed:
                shutil.copyfile(icns, destination)
            for path, data in updates.items():
                path.write_bytes(data)
            info_path.write_bytes(updated_info)
            subprocess.run(sign, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            for path, data in changes.items():
                path.write_bytes(data)
            if previous_icon is not None:
                destination.write_bytes(previous_icon)
            elif icon_changed:
                destination.unlink(missing_ok=True)
            subprocess.run(sign, check=False)
            raise
    register = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/"
                "LaunchServices.framework/Support/lsregister")
    subprocess.run(["/usr/bin/chflags", "nohidden" if public else "hidden", str(app)], check=True)
    # The private copy belongs to YYB. Keep it available by path, but publish only the public copy.
    subprocess.run([register, "-f" if public else "-u", str(app)], check=public)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("native_package")
    parser.add_argument("executable", type=Path)
    parser.add_argument("icon_directory", type=Path)
    parser.add_argument("app_icon", type=Path)
    parser.add_argument("--fallback-package", default="")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        png = Path(directory) / "icon.png"
        build_icon(args.database, args.native_package, args.executable, png, args.fallback_package)
        app_icon(png, args.app_icon)
        print(publish_icon(png, args.icon_directory))
