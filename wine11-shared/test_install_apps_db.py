import json
import tempfile
import unittest
from pathlib import Path

from install_apps_db import install, install_sky


class AppsDatabaseTest(unittest.TestCase):
    def test_installs_three_shared_runtime_entries_and_keeps_existing_apps(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "apps.db"
            db.write_text(json.dumps({"existing": {"exe_name": "Keep Me"}}), encoding="utf-8")

            backup = install(db)
            result = json.loads(db.read_text(encoding="utf-8"))

            self.assertTrue(backup.exists())
            self.assertEqual(result["existing"]["exe_name"], "Keep Me")
            self.assertEqual(result["com.tencent.macexe.com.yybea11"]["exe_name"], "EA App")
            self.assertEqual(result["com.tencent.macexe.com.yybepic11"]["exe_name"], "Epic Games")
            rockstar = result["com.tencent.macexe.com.yybrockstar11"]
            self.assertEqual(rockstar["display_version"], "Wine 11")
            self.assertEqual(rockstar["shortcut_path"], r"C:\YYBFH6\YYBRockstar11Launcher.exe")


    def test_sky_install_only_updates_original_sky_and_fever_cards(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "apps.db"
            entries = {
                "com.tencent.macexe.com.68150014": ("Sky", "YYBSky11Launcher.exe"),
                "com.tencent.macexe.com.fa97cc6f": ("Fever", "YYBFever11Launcher.exe"),
            }
            other = {"com.tencent.macexe.com.yybea11": {"icon_path": "existing-ea.png"}}
            original = {**other, **{key: {"uninstall_path": "original"} for key in entries}}
            db.write_text(json.dumps(original), encoding="utf-8")
            icons = {"Sky": "sky.png", "Fever": "fever.png"}

            backup = install_sky(db, icons)
            result = json.loads(db.read_text(encoding="utf-8"))

            self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), original)
            self.assertEqual(result.keys(), original.keys())
            self.assertEqual(result["com.tencent.macexe.com.yybea11"], other["com.tencent.macexe.com.yybea11"])
            for key, (folder, launcher) in entries.items():
                record = result[key]
                self.assertEqual(record["icon_path"], icons[folder])
                self.assertEqual(record["install_path"], rf"C:\YYBFH6\{folder}")
                self.assertEqual(record["entry_path"], rf"C:\YYBFH6\{folder}\{launcher}")
                self.assertEqual(record["uninstall_path"], "")


if __name__ == "__main__":
    unittest.main()
