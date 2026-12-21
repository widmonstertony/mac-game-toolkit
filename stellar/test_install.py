"""Offline tests. No real Steam accounts, logins or saves."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install as m
from sb_profile import graphics, option, settings
from runtime import fetch, OPTI

GAME = '\t'*5 + '"3489700"\r\n' + '\t'*5 + '{\r\n%s' + '\t'*5 + '}\r\n'
EXTRA = '\t\t"3489700"\r\n\t\t{\r\n\t\t\t"source" "untouched"\r\n\t\t}\r\n'
BEFORE = '[Internationalization]\r\nLanguage=fr\r\n[/Script/SB.SBGameUserSettings]\r\n'
INI = BEFORE + 'ResolutionSizeX=1280\r\nSoundBGMVolume=0.2\r\n[Other]\r\nResolutionSizeX=8192\r\n'


class Registry:
    def __init__(self):
        self.values = {'DirectInput': 'disable', 'DllOverrides': None}

    def get(self, key):
        return self.values[key]

    def set(self, key, val):
        self.values[key] = val


def put(path, value=b''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value)


def fixture(root):
    steam = root / 'Steam'
    library = root / 'Disk With Spaces'
    put(steam / 'steamapps/libraryfolders.vdf', f'"path" "{library}"'.encode())
    app = library / 'steamapps'
    put(app / 'appmanifest_3489700.acf', b'"installdir" "StellarBlade"')
    put(app / 'common/StellarBlade/SB/Binaries/Win64' / m.EXE)
    compat = app / 'compatdata/3489700'
    put(compat / 'notproton-build', m.ENGINE.encode())
    put(compat / 'pfx/user.reg')
    put(compat / 'pfx/drive_c/users/steamuser/AppData/Local/SB/Saved/Config/WindowsNoEditor/GameUserSettings.ini', INI.encode())
    put(steam / 'userdata/1/config/localconfig.vdf', (GAME % '' + EXTRA).encode())
    put(steam / 'compatibilitytools.d' / m.TOOL / 'run')
    (root / 'Highball/engines' / m.ENGINE / 'frameworks/renderer/d3dmetal/external/D3DMetal.framework').mkdir(parents=True)
    layout = m.Layout(root)
    put(layout.files[m.SWITCH], b'old-plugin')
    put(layout.files[m.OPT], b'old-ini')
    link = layout.links['windows']
    link.parent.mkdir(parents=True)
    link.symlink_to(root / 'x64-crossover26.3-r28/wine/nvngx-on-metalfx.dll')
    return layout


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.layout = fixture(self.root)
        self.work = self.root / 'stage'
        for name in self.layout.files:
            put(self.work / name, b'demo')
        for name in ['subject.dylib', 'NativeRuntime/libfsr4hook.dylib', 'Edge.metal']:
            put(self.work / 'graphics' / name)
        self.state, self.edits = m.plan(self.layout, (3472, 2266))
        self.reg = Registry()

    def test_options(self):
        for old in ('', '%command% -foo', '-dx12', 'NOTPROTON_RETINA=0 %command%'):
            txt = EXTRA + GAME % ('\t'*6 + '"LaunchOptions"\t\t"' + old + '"\r\n')
            new, state = option(txt)
            self.assertEqual(option(new)[0], new)
            self.assertEqual(option(new, state)[0], txt)
            self.assertEqual(new.count('NOTPROTON_RETINA='), 1)
            self.assertIn(EXTRA, new)
        with self.assertRaises(ValueError):
            option(GAME % '' + GAME % '')

    def test_graphics(self):
        new, old = graphics(INI, settings(2560, 1600))
        self.assertIn('ResolutionSizeX=2560', new)
        self.assertIn('ResolutionSizeX=8192', new)
        self.assertIn('SoundBGMVolume=0.2', new)
        self.assertEqual(graphics(new, old)[0], INI)
        self.assertEqual(graphics(new, settings(2560, 1600))[0], new)

    def install(self):
        m.install(self.layout, self.work, self.reg, self.state, self.edits)

    def verify_reset(self):
        l = self.layout
        self.assertEqual(l.ini.read_bytes(), INI.encode())
        self.assertEqual(l.files[m.SWITCH].read_bytes(), b'old-plugin')
        self.assertEqual(l.files[m.OPT].read_bytes(), b'old-ini')
        self.assertFalse(l.files['version.dll'].exists())
        self.assertTrue(l.links['windows'].is_symlink())
        self.assertFalse(l.state.exists())
        self.assertFalse(l.bundle.exists())
        self.assertEqual(self.reg.values, Registry().values)

    def test_restore(self):
        self.install()
        l = self.layout
        m.check(l)
        self.assertNotIn('untouched', l.state.read_text())
        self.assertEqual(self.reg.get('DirectInput'), 'force')
        put(l.account, l.account.read_bytes() + b'other changes')
        with self.assertRaises(ValueError):
            self.install()
        m.restore(l, self.reg)
        self.verify_reset()
        self.assertEqual(l.account.read_bytes(), (GAME % '' + EXTRA).encode()+b'other changes')

    def test_transaction(self):
        old = self.layout.ini.read_bytes()
        put(self.layout.ini, b'new data')
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(self.layout.ini.read_bytes(), b'new data')
        self.assertEqual(self.layout.account.read_bytes(), (GAME % '' + EXTRA).encode())
        put(self.layout.ini, old)
        self.verify_reset()

    def test_incompatible_mod_and_modified_cache(self):
        put(self.layout.files['version.dll'], b'some other mod')
        with self.assertRaises(ValueError):
            m.plan(self.layout, (3472, 2266))
        put(self.root / OPTI, b'truncated')
        with self.assertRaises(ValueError):
            fetch(self.root, OPTI)

    def test_running(self):
        for process in ('/Applications/Steam.app/Contents/MacOS/steam_osx', r'S:\SB\SB-Win64-Shipping.exe'):
            with patch('subprocess.check_output', return_value=process):
                with self.assertRaises(ValueError):
                    m.stopped()


if __name__ == '__main__':
    unittest.main()
