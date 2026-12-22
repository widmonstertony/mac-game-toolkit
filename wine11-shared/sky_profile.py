#!/usr/bin/env python3
"""Restore the PC Sky bottle (unified FH6-Clean or dedicated Sky-NativeTouch). Default is read-only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import tempfile

from sky_engine import HERE, TOUCH, verify

SUPPORT = Path.home() / 'Library/Application Support'
YYB = SUPPORT / 'com.tencent.yybmac.wine.engine'
RUNTIME = YYB / 'FH6Runtime'
BOTTLE = 'FH6-Clean'
BOTTLES = ('FH6-Clean', 'Sky-NativeTouch')
PROFILE = json.loads((HERE / 'sky-profile.json').read_text())
PROXY = {
    b'.text': '9ce92cfbe2576d7a6eb369ddf7de63172dc3f81e35eb779adfd7c647f71252d1',
    b'.rdata': '95b69af08109aa45190a2d0ec68dadcc04a1e9b71cb45601f355ce37cdc56476',
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def verify_proxy(path):
    data = path.read_bytes()
    offset = struct.unpack_from('<I', data, 60)[0]
    require(data[offset:offset+6] == b'PE\0\0\x64\x86', '需要 Win64 Vulkan 组件。')
    first = offset + 24 + struct.unpack_from('<H', data, offset+20)[0]
    for i, (name, digest) in enumerate(PROXY.items()):
        start = first + i * 40
        size, _, _, pos = struct.unpack_from('<IIII', data, start + 8)
        require(data[start:start+8].rstrip(b'\0') == name and
                hashlib.sha256(data[pos:pos+size]).hexdigest() == digest,
                'Vulkan 组件不匹配。请使用 llvm-mingw 20261006 UCRT 重建，已有文件不会被覆盖。')


def build_proxy(path, cc):
    subprocess.run([cc, '-O2', '-ffreestanding', '-fno-builtin', '-nostdlib', '-shared',
                    '-Wl,--entry,_DllMainCRTStartup', HERE / 'sky_vulkan_proxy.c',
                    HERE / 'sky_vulkan.def', '-lkernel32', '-o', path], check=True)
    verify_proxy(path)


def resolve_bottle(root, explicit=None):
    if explicit:
        require(explicit in BOTTLES, f'仅支持 {BOTTLES} 容器。')
        return explicit
    for candidate in BOTTLES:
        if (root / 'bottles' / candidate / 'drive_c/FeverApps/sky/Sky.exe').is_file():
            return candidate
    for candidate in BOTTLES:
        if (root / 'bottles' / candidate / 'bottle.json').is_file():
            return candidate
    return BOTTLE


def merge(old):
    require(old.get('name') in BOTTLES and old.get('formatVersion') == 3 and
            old.get('engineID') == TOUCH, '需要格式 3 的 FH6-Clean 或 Sky-NativeTouch 容器和对应触控引擎。')
    return {**old, **PROFILE, 'environment': {**old.get('environment', {}), **PROFILE['environment']}}


def check_bridges(root, bottle):
    reg = (bottle / 'user.reg').read_text()
    section = r'[Software\\Wine\\AppDefaults\\Sky.exe\\DllOverrides]'
    overrides = reg.partition(section)[2].split('\n[', 1)[0]
    require('"vulkan-1"="native"' in overrides and '"winegstreamer"=""' in overrides
            and '"RetinaMode"="y"' in reg and r'"C:\\FeverApps\\sky\\Sky.exe"="~ HIGHDPIAWARE"' in reg,
            '请检查 Sky.exe 的注册表配置。')
    for key, name, mode in [('Sky', '光遇', 'sky'), ('Fever', '网易', 'launcher')]:
        apps = [root / sub / f'应用宝{name} Wine 11桥接器.app'
                for sub in ('bridges.noindex', 'bridges')]
        valid = [app for app in apps if app.is_dir()]
        require(len(valid) == 1, '需要唯一桥接入口 ' + name)
        contents = valid[0] / 'Contents'
        info = plistlib.loads((contents / 'Info.plist').read_bytes())
        target_bottle = info.get('YYBHighballBottle') or 'FH6-Clean'
        require(target_bottle == bottle.name and info.get('YYBFeverServiceMode') == mode
                and (contents / 'Resources/fever-service.exe').is_file()
                and (YYB / 'wine/drive_c/YYBFH6' / key / f'YYB{key}11Launcher.exe').is_file(),
                '桥接不匹配 ' + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--bottle', choices=BOTTLES)
    args = parser.parse_args()
    root = RUNTIME.resolve() if os.path.lexists(RUNTIME) else SUPPORT / 'Highball'
    require((root / 'bin/highball').is_file() and (YYB / 'apps/apps.db').is_file(), '需要 Highball 和应用宝。')
    verify(root / 'engines' / TOUCH, 1)
    bottle_name = resolve_bottle(root, args.bottle)
    bottle = root / 'bottles' / bottle_name
    config = bottle / 'bottle.json'
    require(not bottle.is_symlink() and not config.is_symlink(), '需要独立实体容器目录。')
    raw = config.read_bytes()
    old = json.loads(raw)
    new = merge(old)
    for path in ['FeverApps/sky/Sky.exe', 'Program Files/FeverGames/FeverGamesLauncher.exe',
                 'Program Files/Common Files/FeverGames/FeverGamesService.exe', 'windows/system32/start.exe']:
        require((bottle / 'drive_c' / path).is_file(), f'请先在 {bottle_name} 容器安装 ' + path)
    proxy = bottle / 'drive_c/FeverApps/sky/vulkan-1.dll'
    require(not proxy.is_symlink() and proxy.parent.resolve().is_relative_to(bottle.resolve()),
            '请先确认游戏目录在目标容器内。')
    if proxy.exists():
        verify_proxy(proxy)
    for name in ('网易', '光遇'):
        count = sum((root / directory / f'应用宝{name} Wine 11桥接器.app').exists()
                    for directory in ('bridges.noindex', 'bridges'))
        require(count <= 1, '已存在重复的' + name + '桥接器，停止安装。')
    if not args.apply:
        require(proxy.exists() and new == old and RUNTIME.is_dir(), '需要恢复光遇配置。')
        check_bridges(root, bottle)
        print(f'光遇触控引擎、容器 ({bottle_name})、Vulkan、Retina 和两个桥接入口静态检查通过。')
        return
    ps = subprocess.check_output(['/bin/ps', '-axo', 'comm='], text=True)
    require(not any(Path(p).name.lower() in ('sky.exe', 'fevergameslauncher.exe', 'fevergamesweb.exe',
                'fevergames.exe', 'highball', 'yybmac') for p in ps.splitlines()),
            '请先退出光遇、网易、应用宝和 Highball。')
    cc = os.environ.get('YYB_MINGW') or shutil.which('x86_64-w64-mingw32-clang')
    require(cc and Path(cc).is_file(), '请设置 YYB_MINGW 指向 llvm-mingw 的 x86_64-w64-mingw32-clang。')
    with tempfile.TemporaryDirectory(dir=bottle) as tmp:
        output = Path(tmp) / 'vulkan-1.dll'
        if not proxy.exists():
            build_proxy(output, cc)
        require(config.read_bytes() == raw, '配置已改变，停止写入。')
        if old != new:
            backup = Path(tempfile.mkdtemp(dir=bottle, prefix='sky-backup-')) / 'bottle.json'
            backup.write_bytes(raw)
            print('已备份', backup)
            stage = Path(tmp) / 'bottle.json'
            stage.write_text(json.dumps(new, ensure_ascii=False, indent=2) + '\n')
            os.replace(stage, config)
        if output.exists():
            os.link(output, proxy)
    if not os.path.lexists(RUNTIME):
        RUNTIME.symlink_to(root)
    subprocess.run(['/bin/zsh', HERE / 'install-sky.command'],
                   env=dict(os.environ, YYB_MINGW=cc, YYB_SKY_PROFILE='1', YYB_SKY_BOTTLE=bottle_name), check=True)


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, struct.error, subprocess.CalledProcessError) as e:
        raise SystemExit(str(e))
