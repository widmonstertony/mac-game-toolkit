#!/usr/bin/env python3
"""Install the Mac Steam Stellar Blade profile without copying Steam or Wine account data."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack

from runtime import AMD, DLLS, ENGINE, TOOL, build, digest, plugin
from sb_profile import EXE, REG, display, graphics, locations, option, settings

CAM = 'libstellar-confinement.dylib'
OPT = 'OptiScaler.ini'
BUNDLE = 'StellarFull51'
SWITCH = '87-stellar-pointer.conf'
REGROOT = 'HKCU\\Software\\Wine\\AppDefaults\\' + EXE + '\\'


def stopped():
    output = subprocess.check_output(['/bin/ps', '-axo', 'comm='], text=True)
    for name in output.splitlines():
        if name.strip().replace('\\', '/').split('/')[-1].lower() in (
                'steam_osx', 'steam', 'sb.exe', EXE.lower()):
            raise ValueError('请先正常退出《剑星》，等待云同步后用 ⌘Q 退出 Mac Steam，再双击。')


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError(f'拒绝覆盖符号链接 {path.name}')
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(data)
    try:
        tmp.chmod(mode)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class Registry:
    def __init__(self, support, compat):
        root = support / 'runners' / ('highball-' + ENGINE) / 'root'
        unix = root / 'lib/wine/x86_64-unix'
        self.wine = unix / 'wine'
        self.env = dict(os.environ, CX_ROOT=str(root), WINEPREFIX=str(compat / 'pfx'),
                        WINESERVER=str(root / 'bin/wineserver'), WINELOADER=str(self.wine),
                        WINEDLLPATH=f'{root}/lib/wine/x86_64-windows:{unix}',
                        WINEDEBUG='-all', WINEMSYNC='0', WINEESYNC='0')
        framework = support.parent / 'Highball/engines' / ENGINE / 'frameworks'
        self.env['DYLD_FALLBACK_LIBRARY_PATH'] = f'{framework}/renderer/d3dmetal/external:{framework}'
        self.run('query', r'HKCU\Software')

    def run(self, *args, check=True):
        res = subprocess.run([self.wine, 'reg.exe', *args], env=self.env,
                             capture_output=True, timeout=35)
        if res.returncode and (check or res.returncode != 1):
            raise RuntimeError('无法在《剑星》专用 Wine 环境读写图形或指针设置。')
        return res

    def get(self, group):
        name = REG[group][0]
        result = self.run('query', REGROOT + group, '/v', name, check=False)
        if result.returncode:
            return None
        match = re.search(r'(?im)^[ \t]*' + name + r'[ \t]+REG_SZ[ \t]+([^\r\n]+)',
                          result.stdout.decode(errors='replace'))
        if not match:
            raise ValueError('意外的注册表值类型 ' + name)
        return match[1].strip()

    def set(self, group, value):
        name = REG[group][0]
        if value is None:
            if self.get(group) is not None:
                self.run('delete', REGROOT + group, '/v', name, '/f')
        else:
            self.run('add', REGROOT + group, '/v', name, '/t', 'REG_SZ', '/d', value, '/f')
        if self.get(group) != value:
            raise ValueError('注册表核对失败 ' + name)


class Layout:
    def __init__(self, support):
        self.root = support / 'protonish'
        steam = support / 'Steam'
        self.game, self.compat, self.ini, self.account = locations(steam)
        self.components = self.root / 'game-components/3489700'
        self.bundle = self.components / BUNDLE
        self.backup = self.root / 'backups/stellar-full-51'
        self.state = self.backup / 'installed.json'
        self.cache = support.parent / 'Caches/mac-game-toolkit/stellar'
        self.files = {name: self.game / name for name in (*DLLS, OPT)}
        self.files[CAM] = self.components / CAM
        self.files[SWITCH] = self.root / 'plugins' / SWITCH
        self.links = {}
        for arch, suffix in [('windows', 'dll'), ('unix', 'so')]:
            path = self.compat / f'pfx/.highball-dlss/wine/x86_64-{arch}/nvngx.{suffix}'
            self.links[arch] = path
        tool = steam / 'compatibilitytools.d' / TOOL / 'run'
        stamp = self.compat / 'notproton-build'
        if not tool.is_file() or not stamp.is_file() or stamp.read_text().splitlines()[0] != ENGINE:
            raise ValueError('请先选择 Proton-ish Highball r29 运行一次《剑星》。')
        if not (support / 'Highball/engines' / ENGINE /
                'frameworks/renderer/d3dmetal/external/D3DMetal.framework').is_dir():
            raise ValueError('请先在 Proton-ish 完成 r29 D3DMetal 安装。')


def plan(layout, size):
    options = layout.account.read_bytes()
    ini = layout.ini.read_bytes()
    vdf, changes = option(options.decode())
    cfg, old = graphics(ini.decode(), settings(*size))
    links = {}
    for arch, path in layout.links.items():
        if path.is_symlink():
            target = os.readlink(path)
            if '/x64-crossover26.3-r28/' in target and 'nvngx-on-metalfx.' in target:
                links[arch] = target
            else:
                raise ValueError('发现未知的 NGX 链接，请检查兼容环境。')
    for name, path in layout.files.items():
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('目标文件类型异常 ' + name)
        if name in DLLS and path.exists() and digest(path) != DLLS[name]:
            raise ValueError(f'已存在不同的 {name}，请先检查其他模组。')
    return dict(options=changes, graphics=old, size=size, links=links), [
        (layout.account, options, vdf.encode()), (layout.ini, ini, cfg.encode())]


def change_text(stack, edits):
    for path, old, new in edits:
        if path.read_bytes() != old:
            raise ValueError(f'{path.name} 已被修改，请先退出游戏和 Steam。')
        if old != new:
            atomic(path, new)
            stack.callback(atomic, path, old)


def replace_file(stack, dst, src):
    if dst.is_symlink():
        raise ValueError('不修改符号链接 ' + dst.name)
    if dst.exists():
        old, mode = dst.read_bytes(), dst.stat().st_mode & 0o777
        stack.callback(dst.chmod, mode)
        stack.callback(atomic, dst, old)
    else:
        stack.callback(dst.unlink, missing_ok=True)
    if src is None:
        dst.unlink(missing_ok=True)
    else:
        atomic(dst, src.read_bytes())
        dst.chmod(src.stat().st_mode & 0o777)


def install(layout, work, reg, state, edits):
    if layout.state.exists() or layout.bundle.exists() or layout.bundle.is_symlink():
        raise ValueError('已有安装，请先检查或还原。')
    (work / SWITCH).write_text(plugin(layout.bundle))
    state['reg'] = {k: reg.get(k) for k in REG}
    state['hashes'] = {key: digest(work / key) for key in layout.files}
    state['old'] = []
    layout.components.mkdir(parents=True, exist_ok=True)
    layout.backup.mkdir(parents=True, mode=0o700, exist_ok=True)
    # Never persist localconfig.vdf, a prefix, a whole game ini, or save files.
    for name, dst in layout.files.items():
        if dst.exists():
            atomic(layout.backup / name, dst.read_bytes())
            (layout.backup / name).chmod(dst.stat().st_mode & 0o777)
            state['old'].append(name)
    with ExitStack() as undo:
        (work / 'graphics').rename(layout.bundle)
        undo.callback(layout.bundle.rename, work / 'graphics')
        for name, dst in layout.files.items():
            replace_file(undo, dst, work / name)
        for arch, target in state['links'].items():
            path = layout.links[arch]
            if os.readlink(path) != target:
                raise ValueError('NGX 链接已变化')
            path.unlink()
            undo.callback(path.symlink_to, target)
        for key, (_, new) in REG.items():
            undo.callback(reg.set, key, state['reg'][key])
            reg.set(key, new)
        change_text(undo, edits)
        atomic(layout.state, json.dumps(state, indent=2).encode())
        undo.pop_all()


def restore(layout, reg):
    state = json.loads(layout.state.read_text())
    ini = layout.ini.read_bytes()
    account = layout.account.read_bytes()
    vdf, _ = option(account.decode(), state['options'])
    cfg, _ = graphics(ini.decode(), state['graphics'])
    for key, path in layout.files.items():
        if path.is_symlink() or not path.is_file() or digest(path) != state['hashes'][key]:
            raise ValueError('文件已另行修改，停止自动还原 ' + key)
    for key in state['links']:
        if os.path.lexists(layout.links[key]):
            raise ValueError('NGX 链接已被替换，停止还原。')
    for k, (_, value) in REG.items():
        if reg.get(k) != value:
            raise ValueError('指针或图形组件注册表值已另行更改。')
    with tempfile.TemporaryDirectory(dir=layout.components) as folder, ExitStack() as undo:
        for key, path in layout.files.items():
            replace_file(undo, path, layout.backup / key if key in state['old'] else None)
        for k, (_, value) in REG.items():
            undo.callback(reg.set, k, value)
            reg.set(k, state['reg'][k])
        for key, target in state['links'].items():
            layout.links[key].symlink_to(target)
            undo.callback(layout.links[key].unlink)
        change_text(undo, [(layout.ini, ini, cfg.encode()), (layout.account, account, vdf.encode())])
        bundle = Path(folder) / 'graphics'
        layout.bundle.rename(bundle)
        undo.callback(bundle.rename, layout.bundle)
        layout.state.unlink()
        undo.pop_all()


def check(layout):
    state = json.loads(layout.state.read_text())
    for key, path in layout.files.items():
        if not path.is_file() or digest(path) != state['hashes'][key]:
            raise ValueError('文件有变动 ' + key)
    if option(layout.account.read_bytes().decode())[1]['before'] != state['options']['after']:
        raise ValueError('Steam 启动项已变更')
    for item in ('subject.dylib', 'NativeRuntime/libfsr4hook.dylib', 'Edge.metal'):
        if not (layout.bundle / item).is_file():
            raise ValueError('缺失组件 ' + item)
    print('安装文件和 Steam 入口正常。')
    ini = layout.ini.read_text()
    print('\n'.join(line for line in ini.splitlines() if line.startswith(
        ('ResolutionSizeX=', 'ResolutionSizeY=', 'NvidiaFrameGeneration='))))
    report = layout.bundle / 'NativeRuntime/dist/crossover/status.conf'
    if report.is_file():
        d = dict(line.split('=', 1) for line in report.read_text().splitlines() if '=' in line)
        print('最近一次超分记录', d.get('profile'), d.get('rw'), '×', d.get('rh'), '→',
              d.get('uw'), '×', d.get('uh'), '累计替换', d.get('replaced'))
    log = layout.game / 'OptiScaler.log'
    if log.is_file() and log.stat().st_mtime > layout.state.stat().st_mtime:
        with log.open('rb') as f:
            f.seek(max(0, log.stat().st_size - 4000000))
            lines = f.read().decode(errors='replace').splitlines()
        events = [line[:130] for line in lines if 'FSRFG_Dx12::' in line and
                  ('Activate ' in line or 'Deactivate ' in line or 'CreateContext ' in line)]
        if events:
            print('最近的插帧事件', events[-1])
    print('这是配置和日志检查。标题画面可能不插帧，普通日志没有逐帧统计。')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['install', 'restore', 'check', 'preflight'])
    args = parser.parse_args()
    if platform.system() != 'Darwin' or platform.machine() != 'arm64' or int(platform.mac_ver()[0].split('.')[0]) < 26:
        raise ValueError('需要 Apple 芯片 Mac、macOS 26 或以上及原生 Python 3。')
    layout = Layout(Path.home() / 'Library/Application Support')
    if args.action == 'check' or (args.action == 'install' and layout.state.exists()):
        check(layout)
        return
    if args.action == 'restore':
        stopped()
        restore(layout, Registry(layout.root, layout.compat))
        print('已还原《剑星》原配置。')
        return
    size = display()
    state, edits = plan(layout, size)
    print('找到《剑星》、Proton-ish r29，目标分辨率', *size)
    if size[0] > 3840 or size[1] > 2160:
        if subprocess.run(['xcrun', 'metal', '--version'], capture_output=True).returncode:
            raise ValueError('请在 Xcode 的组件设置中安装 Metal Toolchain，或执行 xcodebuild -downloadComponent MetalToolchain。')
    if args.action == 'preflight':
        return
    stopped()
    layout.root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='stellar-stage-', dir=layout.root) as folder:
        work = Path(folder)
        build(work, layout.cache, *size)
        stopped()
        install(layout, work, Registry(layout.root, layout.compat), state, edits)
    check(layout)
    print('安装完成。请从 Mac Steam 原入口启动《剑星》。')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit('未完成。' + str(exc))
