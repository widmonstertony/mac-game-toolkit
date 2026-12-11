#!/usr/bin/env python3
"""Add the shared Wine 11 launchers to Application Treasure's JSON database."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path


def install(db_path: Path, targets: list[str] | None = None,
            icons: dict[str, str] | None = None) -> Path:
    # Serialize our read/modify/replace with the engine's database lock.
    lock_path = db_path.with_name(f"{db_path.name}.lock")
    with lock_path.open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        return install_locked(db_path, targets, icons or {})


def install_locked(db_path: Path, targets: list[str] | None, icons: dict[str, str]) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = db_path.with_name(f"{db_path.name}.codex-before-launchers-{timestamp}")
    shutil.copy2(db_path, backup_path)

    with db_path.open("r", encoding="utf-8") as handle:
        apps = json.load(handle)
    if not isinstance(apps, dict):
        raise ValueError("apps.db is not a JSON object")

    now = int(time.time())
    base = {
        "app_select_path": "",
        "display_version": "Wine 11",
        "entry_exe_version_code": "",
        "entry_exe_version_name": "",
        "from_app_name": "本地",
        "game_entry_path": "",
        "game_id": "",
        "install_from": "from_local_install",
        "install_time": now,
        "launcher_child_exe": "",
        "launcher_id": "",
        "launcher_metadata_version": 0,
        "launcher_package": "",
        "need_shortcut": 1,
        "shortcut_args": "",
        "shortcut_scene": "",
        "shortcut_type": "",
        "uninstall_key_name": "",
        "uninstall_path": "",
        "version_code": 1,
        "version_name": "Wine 11",
    }
    definitions = {
        "EA": ("yybea11",
            "EA App", "YYBEA11Launcher.exe", "Electronic Arts",
            r"C:\Program Files\Electronic Arts\EA Desktop",
        ),
        "Epic": ("yybepic11",
            "Epic Games", "YYBEpic11Launcher.exe", "Epic Games, Inc.",
            r"C:\Program Files (x86)\Epic Games\Launcher",
        ),
        "Rockstar": ("yybrockstar11",
            "Rockstar Games Launcher", "YYBRockstar11Launcher.exe", "Rockstar Games",
            r"C:\Program Files\Rockstar Games\Launcher",
        ),
        "Fever": ("fa97cc6f", "Fever Games launcher", "YYBFever11Launcher.exe", "NetEase", ""),
        "Sky": ("68150014", "光·遇", "YYBSky11Launcher.exe", "NetEase", ""),
    }
    selected = targets or ["EA", "Epic", "Rockstar"]
    for target in selected:
        suffix, name, launcher, publisher, install_path = definitions[target]
        key = f"com.tencent.macexe.com.{suffix}"
        record = dict(base)
        if target in {"Fever", "Sky"}:
            # These entries live in the Tencent prefix, separate from their
            # actual game installation. Removal must only target the stub.
            install_path = rf"C:\YYBFH6\{target}"
        shortcut = (
            rf"{install_path}\{launcher}"
            if target in {"Fever", "Sky"}
            else rf"C:\YYBFH6\{launcher}"
        )
        record.update(
            entry_path=shortcut,
            exe_name=name,
            icon_path=icons.get(target, ""),
            install_path=install_path,
            publisher=publisher,
            shortcut_path=shortcut,
        )
        apps[key] = record

    temporary_path = db_path.with_name(f".{db_path.name}.{os.getpid()}.tmp")
    try:
        with temporary_path.open("w", encoding="utf-8") as handle:
            json.dump(apps, handle, ensure_ascii=False, indent=4, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, db_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return backup_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--icons", type=Path)
    parser.add_argument("database", type=Path)
    parser.add_argument("targets", nargs="*")
    args = parser.parse_args()
    icons = json.loads(args.icons.read_text(encoding="utf-8")) if args.icons else None
    backup = install(args.database.expanduser(), args.targets, icons)
    print(f"apps.db backup: {backup}")
