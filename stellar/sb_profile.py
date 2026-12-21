"""Steam 3489700 only. Keep variable paths, personal data and save files out of the profile."""
from pathlib import Path
import re
import subprocess

APP = '3489700'
EXE = 'SB-Win64-Shipping.exe'
LAUNCH = {'NOTPROTON_STELLAR_POINTER': '1', 'D3DM_ENABLE_METALFX': '1',
          'NOTPROTON_FSR4_METALFX': '0', 'NOTPROTON_RETINA': '1'}
REG = {'DirectInput': ('MouseWarpOverride', 'force'), 'DllOverrides': ('version', 'native,builtin')}
GAME = re.compile(r'(?ms)^(?P<tabs>\t{5})"3489700"[ \t]*\r?\n(?P=tabs)\{[^\n]*\n(?P<body>.*?)(?=^(?P=tabs)\})')
OPT = re.compile(r'(?im)^[ \t]*"LaunchOptions"[ \t]+"(?P<value>(?:\\.|[^"\\\r\n])*)"[ \t]*\r?\n')


def locations(steam):
    libraries = [steam]
    vdf = steam / 'steamapps/libraryfolders.vdf'
    if vdf.is_file():
        libraries.extend(Path(p) for p in re.findall(r'(?im)^\s*"path"\s*"(/[^"]+)"', vdf.read_text()))
    candidates = {}
    for root in libraries:
        apps = root / 'steamapps'
        manifest = apps / 'appmanifest_3489700.acf'
        if not manifest.is_file():
            continue
        name = re.search(r'(?im)^\s*"installdir"\s*"([^"/\\]+)"', manifest.read_text())
        if not name or name[1] in ('.', '..'):
            continue
        game = apps / 'common' / name[1] / 'SB/Binaries/Win64'
        if (game / EXE).is_file():
            candidates[game.resolve()] = apps
    if len(candidates) != 1:
        raise ValueError('需要唯一一份已安装的 Steam《剑星》。')
    game, apps = next(iter(candidates.items()))
    prefixes = {(base / 'compatdata/3489700').resolve() for base in (apps, steam / 'steamapps')
                if (base / 'compatdata/3489700/pfx/user.reg').is_file()}
    if len(prefixes) != 1:
        raise ValueError('请先用 Highball r29 从 Mac Steam 启动《剑星》一次，退出并等待同步。')
    compat = prefixes.pop()
    ini = compat / 'pfx/drive_c/users/steamuser/AppData/Local/SB/Saved/Config/WindowsNoEditor/GameUserSettings.ini'
    if not ini.is_file():
        raise ValueError('游戏未生成 GameUserSettings.ini，请先进入游戏一次。')
    accounts = [p for p in steam.glob('userdata/*/config/localconfig.vdf')
                if GAME.search(p.read_bytes().decode('utf-8'))]
    if len(accounts) != 1:
        raise ValueError('未找到唯一配置过《剑星》的 Steam 用户，未修改账户配置。')
    return game, compat, ini, accounts[0]


def option(text, restore=None):
    games = list(GAME.finditer(text))
    if len(games) != 1:
        raise ValueError('Steam 游戏记录不唯一')
    g = games[0]
    body = g['body']
    opts = list(OPT.finditer(body))
    if len(opts) > 1 or (not opts and '"launchoptions"' in body.lower()):
        raise ValueError('无法安全读取 Steam 启动项')
    m = opts[0] if opts else None
    old = m['value'] if m else None
    if restore is not None:
        if old != restore['after']:
            raise ValueError('Steam 启动项已被手动修改，停止还原。')
        new = restore['before']
    else:
        value = old or '%command%'
        if '%command%' not in value:
            if any(c in value for c in '|;&\n\r'):
                raise ValueError('请先检查自定义启动命令')
            value = '%command% ' + value
        if value.count('%command%') != 1:
            raise ValueError('启动项中有重复的 %command%')
        prefix, rest = value.split('%command%')
        for key in LAUNCH:
            prefix = re.sub(r'(?<!\S)' + key + r'=\S+\s*', '', prefix)
        new = ' '.join(k + '=' + v for k, v in LAUNCH.items()) + ' ' + prefix + '%command%' + rest
    if m:
        if new is None:
            body = body[:m.start()] + body[m.end():]
        else:
            body = body[:m.start('value')] + new + body[m.end('value'):]
    else:
        nl = '\r\n' if '\r\n' in text else '\n'
        body = g['tabs'] + '\t"LaunchOptions"\t\t"' + new + '"' + nl + body
    return text[:g.start('body')] + body + text[g.end('body'):], dict(before=old, after=new)


def display():
    result = subprocess.check_output(['/usr/bin/osascript', '-l', 'JavaScript', '-e',
        'ObjC.import("AppKit"); var s=$.NSScreen.screens.objectAtIndex(0);'
        'var z=s.frame.size; [Math.round(z.width*s.backingScaleFactor),'
        'Math.round(z.height*s.backingScaleFactor)].join("x")'], text=True)
    width, height = map(int, result.strip().split('x'))
    if not (800 <= width <= 7680 and 600 <= height <= 4320):
        raise ValueError('请将游戏主屏幕设为支持的横向分辨率。')
    return width, height


def settings(width, height):
    opts = dict(FrameLimit='FrameLimit_120', ResolutionSizeX=str(width), ResolutionSizeY=str(height),
                FullscreenMode='1', PreferredFullscreenMode='1', bUseDynamicResolution='False',
                bUseVSync='False', SharpenDLSS='0.000000')
    for key in ('NvidiaDLSS', 'NvidiaFrameGeneration', 'NvidiaReflexLowLatency', 'UpscalerType'):
        opts[key] = 'SB_GAMEUSERSETTINGS_LOW'
    for key in ('AmdFSR3', 'AmdFrameInterpolation', 'IntelXeSS', 'SavedNvidiaFrameGeneration',
                'SavedNvidiaReflexLowLatency', 'SavedAmdFrameInterpolation'):
        opts[key] = 'SB_GAMEUSERSETTINGS_OFF'
    return opts


def graphics(text, values):
    section = re.compile(r'(?ms)^\[/Script/SB\.SBGameUserSettings\][ \t]*\r?\n(.*?)(?=^\[|\Z)')
    matches = list(section.finditer(text))
    if len(matches) != 1:
        raise ValueError('不支持的《剑星》配置格式')
    m = matches[0]
    body, prev = m[1], {}
    nl = '\r\n' if '\r\n' in text else '\n'
    for key, value in values.items():
        pattern = re.compile(r'(?im)^' + re.escape(key) + r'[ \t]*=([^\r\n]*)(\r?\n|$)')
        found = list(pattern.finditer(body))
        if len(found) > 1:
            raise ValueError('配置项重复 ' + key)
        prev[key] = found[0][1] if found else None
        if found:
            body = pattern.sub(lambda x: '' if value is None else key + '=' + value + x[2], body)
        elif value is not None:
            if body and not body.endswith('\n'):
                body += nl
            body += key + '=' + value + nl
    return text[:m.start(1)] + body + text[m.end(1):], prev
