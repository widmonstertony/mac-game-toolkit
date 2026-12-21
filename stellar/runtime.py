"""Rebuild the verified game-local plug-in from pinned upstream releases."""
import configparser
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MOUSE = HERE.parent / 'wine11-shared/mouse'
ENGINE = 'x64-crossover26.3-r29'
TOOL = 'protonish-highball-' + ENGINE
FSR = 'fsr4-mac-v5.1-crossover.zip'
OPTI = 'Optiscaler_0.9.4-final.20260718._MM.7z'
PACKAGES = {
    FSR: ('UzenUPoZiTiV4ik/fsr4-native-macos/releases/download/crossover-v5.1/',
          'f3f9a9e1b0c0fdee5576ac29b77ade0b9bd00c93379258c00ce085acbbed09a8'),
    OPTI: ('optiscaler/OptiScaler/releases/download/v0.9.4/',
           '575cb4df866116093df75af607e37fd70e10f5163e0f23fd5c804142e80ef0ad')
}
AMD = 'amd_fidelityfx_framegeneration_dx12.dll'
DLLS = {
    'version.dll': 'fbfb6676b829dad7e020fb830586a16aa0ec6add78016db48ef12e2ae1803231',
    AMD: '02297beedd285e822d3a64f314cf00faf378dcec0edc47ff0c4dd71b3a8c2f18'
}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def fetch(cache, name):
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / name
    url, expected = PACKAGES[name]
    if not path.exists():
        import tempfile
        print('下载并核验', name, flush=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            part = Path(tmp) / name
            subprocess.run(['/usr/bin/curl', '-q', '--proto', '=https', '--proto-redir',
                            '=https', '-fL', '--retry', '3', '--connect-timeout', '20',
                            '--max-time', '900', '-o', part, 'https://github.com/' + url + name], check=True)
            if digest(part) != expected:
                raise ValueError('下载校验失败 ' + name)
            part.replace(path)
    if path.is_symlink() or digest(path) != expected:
        raise ValueError(f'缓存校验失败，请移走该文件后重试 {path}')
    return path


def opti_files(work, archive):
    subprocess.run(['/usr/bin/tar', '-xf', archive, 'OptiScaler.dll', AMD, 'OptiScaler.ini'],
                   cwd=work, check=True)
    (work / 'OptiScaler.dll').rename(work / 'version.dll')
    for name, expected in DLLS.items():
        if digest(work / name) != expected:
            raise ValueError('插件校验失败 ' + name)
    ini = work / 'OptiScaler.ini'
    cfg = configparser.RawConfigParser(strict=False)
    cfg.optionxform = str
    cfg.read(ini, encoding='utf-8-sig')
    for section, pairs in json.loads((HERE / 'optiscaler.json').read_text()).items():
        for k, v in pairs.items():
            if k not in cfg[section]:
                raise ValueError(f'OptiScaler 缺少 {section}.{k}')
            cfg[section][k] = v
    with ini.open('w', encoding='utf-8', newline='\r\n') as out:
        cfg.write(out)


def build(work, cache, width, height):
    work, cache = work.resolve(), cache.resolve()
    fsr = fetch(cache, FSR)
    opti_files(work, fetch(cache, OPTI))
    print('准备 FSR 4 Full 和触控板组件…', flush=True)
    # ditto preserves the release's executable bits and relative symlinks.
    subprocess.run(['/usr/bin/ditto', '-x', '-k', fsr, work], check=True)
    package = work / FSR[:-4]
    rt = package / 'NativeRuntime'
    if width > 3840 or height > 2160:
        env = dict(os.environ, PATH=str(package / 'tools/bin') + ':' + os.environ['PATH'])
        for ae in ('0', '1'):
            cmd = [sys.executable, package / 'tools/fsr411/compile_fsr411.py',
                   '--root', package, '--builddir', rt / 'build', '--res', '4320',
                   '--profile', 'exact-fast', '--depth-inverted', '1', '--low-res-mv', '1',
                   '--jittered-mv', '0', '--auto-exposure', ae, '--colorspace', '0',
                   '--optimize', '1', '--external-post-cnb', '1']
            result = subprocess.check_output(cmd, env=env, cwd=package, text=True)
            info = json.loads(result.splitlines()[-1])
            if not info['complete'] or info['kernels'] != 32:
                raise ValueError('高分辨率着色器编译不完整')
    bundle = work / 'graphics'
    bundle.mkdir()
    rt.rename(bundle / 'NativeRuntime')
    rt = bundle / 'NativeRuntime'
    (rt / 'dist/crossover').mkdir(exist_ok=True, parents=True)
    (rt / 'override-mode').write_text('full\n')
    (bundle / 'enabled').touch()
    (bundle / 'fg-settings.conf').write_text('mode=metalfx\n')
    shutil.copyfile(HERE / 'Edge.metal', bundle / 'Edge.metal')
    camera, adapter = work / 'libstellar-confinement.dylib', bundle / 'subject.dylib'
    common = ['-dynamiclib', '-O2', '-fobjc-arc', '-arch', 'x86_64', '-arch', 'arm64']
    subprocess.run(['xcrun', 'clang', *common, '-mmacosx-version-min=14.0', '-framework',
                    'AppKit', '-framework', 'CoreGraphics', '-install_name', '@rpath/' + camera.name,
                    MOUSE / 'stellar-confinement.m', '-o', camera], check=True)
    subprocess.run(['xcrun', 'clang++', *common, '-std=c++17', '-mmacosx-version-min=26.0',
                    '-framework', 'Foundation', '-framework', 'Metal', '-framework', 'MetalFX',
                    '-install_name', '@rpath/subject.dylib', '-Wl,-rpath,@loader_path/NativeRuntime',
                    '-L' + str(rt), '-Wl,-needed-lfsr4hook', HERE / 'Edge.mm', '-o', adapter], check=True)
    for binary in (camera, adapter):
        subprocess.run(['codesign', '--force', '--sign', '-', binary], check=True)
        subprocess.run(['codesign', '--verify', '--all-architectures', binary], check=True)
    if '@rpath/libfsr4hook.dylib' not in subprocess.check_output(['otool', '-L', adapter], text=True):
        raise ValueError('FSR 4 未链接')


def plugin(bundle):
    if any(c in str(bundle) for c in '\n\r'):
        raise ValueError('不支持含换行符的路径')
    rt = bundle / 'NativeRuntime'
    return f"""[NOTPROTON_STELLAR_POINTER]
label = Stellar Blade • FSR 4 Full + OptiScaler FG + Edge
description = Full upscaling, OptiScaler FSR FG 2x via DLSSG and pointer confinement.
section = dev
tools = {TOOL}
on = 1
inject = 1
requires = {bundle}/subject.dylib
env = HB_STELLAR_CONFINEMENT=1
env = FSR4_VERSION=4.1.1
env = FSR4_PROFILE=exact-fast
env = FSR4_GLOBAL_MODE=full
env = FSR4_BOTTLE_ASSETS={rt}
env = FSR4_FG_SETTINGS={bundle}/fg-settings.conf
env = FSR4_HOOK_LOG={bundle}/stellar.fsr.log
env = FSR4_SETTINGS=none
env = FSR4_REPLACE=1
env = FSR4_ROOT={rt}
env = FSR4_FG=metalfx
env = STELLAR_EDGE_DIR={bundle}
"""
