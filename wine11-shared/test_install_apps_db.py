import json
import tempfile
import unittest
from pathlib import Path

from install_apps_db import install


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

    def test_bridge_icons_are_target_specific(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sky_icon = root / "sky.png"
            sky_icon.touch()
            db = root / "apps.db"
            original = {"sky": {"icon_path": str(sky_icon)}}
            db.write_text(json.dumps(original), encoding="utf-8")
            ea_icon = str(root / "ea.png")

            install(db, ["EA", "Epic"], {"EA": ea_icon})
            result = json.loads(db.read_text(encoding="utf-8"))

            self.assertEqual(result["sky"], original["sky"])
            self.assertEqual(result["com.tencent.macexe.com.yybea11"]["icon_path"], ea_icon)
            self.assertEqual(result["com.tencent.macexe.com.yybepic11"]["icon_path"], "")

    def test_sky_and_fever_keep_original_cards_and_uninstall_only_the_stubs(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "apps.db"
            entries = {
                "com.tencent.macexe.com.68150014": ("Sky", "YYBSky11Launcher.exe"),
                "com.tencent.macexe.com.fa97cc6f": ("Fever", "YYBFever11Launcher.exe"),
            }
            db.write_text(json.dumps({key: {"uninstall_path": "original"} for key in entries}))

            install(db, ["Sky", "Fever"])
            result = json.loads(db.read_text(encoding="utf-8"))

            self.assertEqual(result.keys(), entries.keys())
            for key, (folder, launcher) in entries.items():
                record = result[key]
                self.assertEqual(record["install_path"], rf"C:\YYBFH6\{folder}")
                self.assertEqual(record["entry_path"], rf"C:\YYBFH6\{folder}\{launcher}")
                self.assertEqual(record["uninstall_path"], "")

if __name__ == "__main__":
    unittest.main()
