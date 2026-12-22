#!/usr/bin/env python3
"""Verify (and optionally verify hashes for) the unified x64 Wine 11 runtime layout.

Layout checked by this tool:
  - One shared x64 CrossOver 26.3 engine: Highball/engines/x64-crossover26.3-sky-touch
  - Lightweight r29 symlink shim for Proton-ish (Highball/engines/x64-crossover26.3-r29 and
    protonish/runners/highball-x64-crossover26.3-r29/root) keeping Steam bridge DLLs intact
  - Unified x64 bottle FH6-Clean shared by Sky/Fever/EA/Epic/Rockstar and Steam Stellar Blade
    (Steam/steamapps/compatdata/3489700/pfx -> Highball/bottles/FH6-Clean)
  - Optional MACxus Forza Horizon 6 Xbox check: shares x64-crossover26.3-sky-touch frameworks
    and D3DMetal while retaining its isolated 1809 wineserver and xbox-highball system32 layer.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

from sky_engine import TOUCH, verify

SUPPORT = Path.home() / 'Library/Application Support'
HIGHBALL = SUPPORT / 'Highball'
PROTONISH = SUPPORT / 'protonish'
STEAM = SUPPORT / 'Steam'
MACXUS = SUPPORT / 'MACxus'
BOTTLE = 'FH6-Clean'
R29 = 'x64-crossover26.3-r29'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def find_broken_symlinks(root):
    broken = []
    if not root.exists():
        return broken
    for dp, dns, fns in os.walk(root):
        for name in dns + fns:
            p = Path(dp) / name
            if p.is_symlink() and not p.exists():
                broken.append((str(p), os.readlink(p)))
    return broken


def check_unified_engine(highball=HIGHBALL, protonish=PROTONISH):
    sky = highball / 'engines' / TOUCH
    verify(sky, 1)
    r29_hb = highball / 'engines' / R29
    r29_pr = protonish / 'runners' / ('highball-' + R29) / 'root'
    if r29_hb.exists():
        require((r29_hb / 'engine').is_symlink() and (r29_hb / 'engine').resolve() == (sky / 'engine').resolve(),
                'Highball r29 engine 未指向统一触控引擎。')
        require((r29_hb / 'frameworks').is_symlink() and (r29_hb / 'frameworks').resolve() == (sky / 'frameworks').resolve(),
                'Highball r29 frameworks 未指向统一触控引擎。')
        require(not find_broken_symlinks(r29_hb), 'Highball r29 存在断链。')
    if r29_pr.exists():
        require((r29_pr / 'bin').is_symlink() and (r29_pr / 'bin').resolve() == (sky / 'engine/bin').resolve(),
                'Proton-ish r29 bin 未指向统一触控引擎。')
        require((r29_pr / 'frameworks').is_symlink() and (r29_pr / 'frameworks').resolve() == (sky / 'frameworks').resolve(),
                'Proton-ish r29 frameworks 未指向统一触控引擎。')
        for rel in ('lib/wine/x86_64-unix/lsteamclient.so', 'lib/wine/x86_64-windows/lsteamclient.dll',
                    'lib/wine/i386-windows/lsteamclient.dll', 'lib/wine/x86_64-windows/ntdll.dll'):
            require((r29_pr / rel).is_file(), 'Proton-ish r29 缺少 Steam 桥接组件 ' + rel)
        require(not find_broken_symlinks(r29_pr), 'Proton-ish r29 存在断链。')


def check_unified_stellar_prefix(highball=HIGHBALL, steam=STEAM):
    bottle = highball / 'bottles' / BOTTLE
    pfx = steam / 'steamapps/compatdata/3489700/pfx'
    if not pfx.exists() and not pfx.is_symlink():
        return False
    require(pfx.is_symlink() and pfx.resolve() == bottle.resolve(),
            f'剑星 compatdata/3489700/pfx 未软链至统一容器 {BOTTLE}。')
    require((bottle / 'drive_c/highball/ngx/nvngx.dll').is_file(), '缺少统一容器中的剑星 nvngx.dll。')
    require((bottle / 'dosdevices/s:').is_symlink(), '缺少统一容器中的 Steam 库盘符 s:。')
    return True


def check_macxus_fh6(highball=HIGHBALL, macxus=MACXUS):
    lh_path = macxus / 'local-highball.json'
    if not lh_path.is_file():
        return False
    sky = highball / 'engines' / TOUCH
    lh = json.loads(lh_path.read_text())
    require(Path(lh['engineRoot']).resolve() == sky.resolve(), 'MACxus local-highball.json 未指向统一引擎。')
    for fpath, expected in lh.get('sha256', {}).items():
        require(Path(fpath).is_file() and sha256(fpath) == expected, 'MACxus 引擎校验失败 ' + fpath)
    pf_path = macxus / 'external-highball/fh6-prior-fixes/prior-fixes.json'
    if pf_path.is_file():
        pf = json.loads(pf_path.read_text())
        layer = pf_path.parent
        prefix = macxus / 'bottles/xbox-highball'
        for rel, expected in pf.get('files', {}).items():
            require(sha256(layer / rel) == expected, 'MACxus fh6-prior-fixes 校验失败 ' + rel)
            if rel.startswith('system32/'):
                require(sha256(prefix / 'drive_c/windows' / rel) == expected, 'xbox-highball system32 校验失败 ' + rel)
        require(not find_broken_symlinks(layer), 'MACxus fh6-prior-fixes 存在断链。')
    profile_path = macxus / 'external-highball/fh6-profile.json'
    if profile_path.is_file():
        profile = json.loads(profile_path.read_text())
        for fpath, expected in profile.get('verifiedFiles', {}).items():
            require(Path(fpath).is_file() and sha256(fpath) == expected, 'MACxus fh6-profile 校验失败 ' + fpath)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-macxus', action='store_true')
    args = parser.parse_args()
    check_unified_engine()
    has_stellar = check_unified_stellar_prefix()
    has_macxus = False if args.skip_macxus else check_macxus_fh6()
    parts = ['统一触控引擎 (x64-crossover26.3-sky-touch)', 'Proton-ish r29 软链层']
    if has_stellar:
        parts.append('剑星→FH6-Clean 共享容器')
    if has_macxus:
        parts.append('MACxus 地平线 6 Xbox 引擎与 SHA256 校验')
    print('统一运行环境校验通过：' + '、'.join(parts) + '。')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as e:
        raise SystemExit(str(e))
