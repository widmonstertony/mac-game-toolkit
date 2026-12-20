#!/usr/bin/env python3
"""Reinstall the Xbox FH6 MetalFX v4 preset locally. No network or game launch."""
import argparse
import ctypes
import hashlib
import json
import os
import plistlib
import shutil
import subprocess as sp
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
SUPPORT = HOME / 'Library/Application Support/MetalHorizon'
DOMAIN = 'io.github.alexandreunitypro.metalhorizon'
PLAY = Path('Contents/Resources/metalhorizon-play.sh')
ORIGINAL = 'eff25e61b2dda8bc90d973c2d7f25519ed2acd1607789363c9821e1a153356fc'
LOCAL_SO = '9ade249e33b4f80fcac2c3b7dc509c3cae7c2f67e958c315447c16d7c64226bf'
V4 = 'dd447ebd6fdf66f1abcfc6447eea3bca049ce76e099fb43dfd8c2a78c6be9ead'
SO = 'fx/aarch64-unix/nvngx.so'
DLL = 'fx/aarch64-windows/nvngx.dll'
PREFS = json.loads((HERE / 'launcher.json').read_text())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    sp.run(args, check=True)


def prefs():
    return plistlib.loads(sp.check_output(['defaults', 'export', DOMAIN, '-']))


def set_keys(values):
    for key, value in values.items():
        require(key in PREFS, '未知偏好键')
        if value is None:
            if key in prefs():
                run('defaults', 'delete', DOMAIN, key)
        else:
            kind = {bool: '-bool', int: '-int', str: '-string'}[type(value)]
            run('defaults', 'write', DOMAIN, key, kind, str(value))


def graphics(raw, exact):
    data = json.loads((HERE / 'graphics.json').read_text())
    tree = ET.fromstring(raw, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    require(tree.tag == 'UserConfig' and tree.get('Version') == '52', '仅验证过 UserConfig 52')
    changes = []
    for group, items in data.items():
        for key, value in items.items():
            if not exact and key in ('ResolutionWidth', 'ResolutionHeight'):
                continue
            option = group == 'options'
            nodes = tree.findall(f'.//option[@id="{key}"]' if option else './/' + key)
            require(len(nodes) == 1, '配置不匹配，请检查字段 ' + key)
            node = nodes[0]
            attrs = {'value': value} if option else value
            if any(node.get(k) != v for k, v in attrs.items()):
                changes.append(key)
                if not option and 'value' not in attrs:
                    for k in ('value', 'name'):
                        node.attrib.pop(k, None)
                node.attrib.update(attrs)
    return (ET.tostring(tree, encoding='utf-8') if changes else raw), changes


def write_file(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def check_idle():
    names = sp.check_output(['/bin/ps', '-axo', 'comm='], text=True).lower()
    require(not any(Path(n).name in ('metalhorizon', 'forzahorizon6.exe', 'metalhorizon x')
                    for n in names.splitlines()), '请等待 Xbox 同步完成并退出游戏和 MetalHorizon。')


def script(app):
    info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
    require(info['CFBundleIdentifier'] == DOMAIN and info['CFBundleShortVersionString'] == '4.0.1',
            '仅适配 MetalHorizon X 4.0.1')
    run('codesign', '--verify', '--strict', app)
    body = (app / PLAY).read_text()
    hook = (HERE / 'edge-setup.sh').read_text()
    marker = 'if [ -n "$' + '{MH_DRY_RUN:-}" ]; then'
    original = body.replace(hook + marker, marker, 1)
    require(original.count(marker) == 1 and hashlib.sha256(original.encode()).hexdigest() == ORIGINAL,
            '启动脚本有其他修改，停止覆盖。')
    return original.replace(marker, hook + marker)


def build_app(app, dest, body):
    run('ditto', app, dest)
    (dest / PLAY).write_text(body)
    run('/bin/bash', '-n', dest / PLAY)
    run('codesign', '--force', '--sign', '-',
        '--preserve-metadata=identifier,entitlements,flags,runtime', dest)
    require(script(dest) == body, '启动脚本校验失败')


def swap(a, b):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renamex_np(os.fsencode(a), os.fsencode(b), 2):
        raise OSError(ctypes.get_errno(), '无法原子交换 App，请检查应用管理权限。')


def build_edge(dest, d3d, dll):
    for item in (SO, DLL):
        (dest / item).parent.mkdir(parents=True)
    run('xcrun', 'clang++', '-arch', 'arm64', '-std=c++17', '-mmacosx-version-min=27.0',
        '-fobjc-arc', '-O2', '-framework', 'Foundation', '-framework', 'Metal',
        '-framework', 'MetalFX', '-dynamiclib', '-fvisibility=hidden', HERE / 'Edge.mm',
        '-Wl,-reexport_library,' + str(d3d / 'external/libd3dshared.dylib'),
        '-Wl,-rpath,' + str(d3d / 'external'), '-o', dest / SO)
    run('codesign', '--verify', dest / SO)
    (dest / DLL).symlink_to(dll)
    shutil.copyfile(HERE / 'Edge.metal', dest / 'Edge.metal')
    (dest / 'enabled').touch()
    (dest / 'v4.sha256').write_text(sha(dest / SO))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--check', action='store_true')
    parser.add_argument('--exact-resolution', action='store_true')
    parser.add_argument('--app', type=Path)
    args = parser.parse_args()
    app = args.app or HOME / 'Applications/MetalHorizon.app'
    if not args.app and not app.exists():
        app = Path('/Applications/MetalHorizon.app')
    app = app.resolve()
    require(app.name == 'MetalHorizon.app', '请选择原名 MetalHorizon.app')
    body = script(app)
    original_body = (app / PLAY).read_text()
    patch = body != original_body
    current = prefs()
    require(current.get('metalhorizon.edition') == 'xbox', '先在启动器选择 Xbox 版。')
    game = Path(current['metalhorizon.gameDirectory']).expanduser()
    require(game.is_absolute() and (game / 'forzahorizon6.exe').is_file(), '请在启动器选择已安装的 FH6。')
    configs = list(game.glob('.metalhorizon-native/drive_c/users/*/AppData/Local/Packages/'
                              'Microsoft.ForteBaseGame_8wekyb3d8bbwe/PersistentLocalStorage/'
                              'LocalStorage_Shared/ForzaUserConfigSelections/UserConfigSelections'))
    require(len(configs) == 1 and configs[0].is_file() and not configs[0].is_symlink(),
            '未找到唯一 Xbox 设置，请用 Native 引擎先正常进游戏一次。')
    config = configs[0]
    raw = config.read_bytes()
    new, keys = graphics(raw, args.exact_resolution)
    delta = {k: v for k, v in PREFS.items() if current.get(k) != v}
    edge = SUPPORT / 'FH6-Edge'
    d3d = SUPPORT / 'D3DMetal'
    dll = d3d / 'wine/aarch64-windows/nvngx-on-metalfx.dll'
    plist = d3d / 'external/D3DMetal.framework/Versions/A/Resources/Info.plist'
    require(not current.get('metalhorizon.d3dmetalDirectory') and not current.get('metalhorizon.engineDirectory'),
            '仅支持启动器默认引擎目录。')
    require((SUPPORT / 'Snow Leopard Engine/VERSION').read_text().strip() == '3.0.0'
            and plistlib.loads(plist.read_bytes())['CFBundleShortVersionString'] == '4.0b4'
            and dll.is_file() and (d3d / 'external/libd3dshared.dylib').is_file(), '引擎组件或版本不符')
    require(sha(HERE / 'Edge.metal') == V4, 'v4 shader 校验失败')
    create = not edge.exists()
    if not create:
        stamp = edge / 'v4.sha256'
        require(not edge.is_symlink() and sha(edge / 'Edge.metal') == V4 and
                (edge / DLL).samefile(dll) and sha(edge / SO) in
                (LOCAL_SO, stamp.read_text().strip() if stamp.is_file() else None),
                '已有不同的 FH6-Edge，请先手动备份并移出。')
    enable = not (edge / 'enabled').is_file()
    print('需更新的画质项', keys, '启动器选项', list(delta))
    print('需安装启动脚本', patch, '需编译组件', create, '需开启 v4', enable)
    if not (keys or delta or patch or create or enable):
        print('MetalFX v4 静态配置匹配。')
        return
    if not args.apply:
        raise SystemExit(2)
    check_idle()
    backup = Path(tempfile.mkdtemp(prefix='v4-backup-', dir=SUPPORT))
    print('本机私有备份', backup)
    (backup / 'UserConfigSelections').write_bytes(raw)
    old = {k: current.get(k) for k in delta}
    (backup / 'previous.json').write_text(json.dumps(old, indent=2))
    with tempfile.TemporaryDirectory(dir=app.parent) as folder, tempfile.TemporaryDirectory(dir=SUPPORT) as tmp:
        stage = Path(folder) / 'MetalHorizon.app'
        package = Path(tmp) / 'FH6-Edge'
        if create:
            build_edge(package, d3d, dll)
        if patch:
            run('ditto', '-c', '-k', '--keepParent', app, backup / 'original.zip')
            build_app(app, stage, body)
        check_idle()
        latest = prefs()
        require(config.read_bytes() == raw and (app / PLAY).read_text() == original_body and
                all(latest.get(k) == current.get(k) for k in PREFS), '安装期间配置发生改变，停止。')
        swapped = installed = wrote = changed = False
        try:
            if create:
                package.rename(edge)
                installed = True
            elif enable:
                (edge / 'enabled').touch(exist_ok=False)
            if patch:
                swap(stage, app)
                swapped = True
                run('codesign', '--verify', '--strict', app)
            if keys:
                write_file(config, new)
                wrote = True
            if delta:
                changed = True
                set_keys(delta)
            after = prefs()
            require(all(after.get(k) == v for k, v in PREFS.items()) and config.read_bytes() == new
                    and (app / PLAY).read_text() == body, '写入后校验失败')
        except BaseException:
            if swapped:
                swap(stage, app)
            if installed:
                edge.rename(package)
            elif not create and enable:
                (edge / 'enabled').unlink(missing_ok=True)
            if wrote:
                write_file(config, raw)
            if changed:
                set_keys(old)
            raise
    print('已恢复。请从 MetalHorizon 原入口启动 FH6。')


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, ET.ParseError, sp.CalledProcessError) as exc:
        raise SystemExit(str(exc))
