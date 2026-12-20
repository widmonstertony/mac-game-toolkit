"""Personal migration of the matched Wine modules. No game, bottle or credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ENGINES = Path.home() / 'Library/Application Support/Highball/engines'
BASE = 'x64-crossover26.3-r28'
TOUCH = 'x64-crossover26.3-sky-touch'
LOADER = 'engine/bin/wine'
LINK = '../lib/wine/x86_64-unix/wine'
FILES = json.loads((HERE / 'touch/engine-hashes.json').read_text())


def verify(folder, version, kit=False):
    for name, pair in FILES.items():
        if name == LOADER and kit:
            continue
        file = folder / name
        if not file.resolve().is_relative_to(folder.resolve()) or not file.is_file():
            raise ValueError('文件缺失或指向外部 ' + name)
        if hashlib.sha256(file.read_bytes()).hexdigest() != pair[version]:
            raise ValueError('版本不匹配 ' + name)
    if version and not kit and (not (folder / LOADER).is_symlink() or os.readlink(folder / LOADER) != LINK):
        raise ValueError('Wine Loader 链接不匹配')


def migrate(engines, kit, export):
    base, target = engines / BASE, engines / TOUCH
    if export:
        verify(target, 1)
        if kit.is_relative_to(HERE.parent):
            raise ValueError('私有模块请保存到仓库外。')
    else:
        verify(base, 0)
        verify(kit, 1, kit=True)
        if target.exists():
            verify(target, 1)
            print('已安装匹配的触控引擎。')
            return
    dest = kit if export else target
    if os.path.lexists(dest):
        raise ValueError('目标已存在，停止覆盖。')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / TOUCH
        if not export:
            subprocess.run(['/usr/bin/ditto', base, stage], check=True)
        for name in FILES:
            if name == LOADER:
                continue
            output = stage / name
            output.parent.mkdir(exist_ok=True, parents=True)
            output.unlink(missing_ok=True)
            shutil.copy2((target if export else kit) / name, output)
        if not export:
            (stage / LOADER).unlink()
            (stage / LOADER).symlink_to(LINK)
        verify(stage, 1, kit=export)
        stage.rename(dest)
    print('校验完成', dest)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['export', 'import'])
    parser.add_argument('kit', type=Path)
    args = parser.parse_args()
    migrate(ENGINES, args.kit.expanduser().resolve(), args.operation == 'export')
