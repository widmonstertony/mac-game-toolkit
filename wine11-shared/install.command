#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
YYB_ENGINE_HOME="$HOME/Library/Application Support/com.tencent.yybmac.wine.engine"
RUNTIME_HOME="$YYB_ENGINE_HOME/FH6Runtime"
BOTTLE_DRIVE_C="$RUNTIME_HOME/bottles/FH6-Clean/drive_c"
YYB_LAUNCHER_DIR="$YYB_ENGINE_HOME/wine/drive_c/YYBFH6"
APPS_DB="$YYB_ENGINE_HOME/apps/apps.db"
BRIDGE_APPS="$RUNTIME_HOME/bridges.noindex"
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
MINGW="${YYB_MINGW:-$(command -v x86_64-w64-mingw32-gcc || true)}"
BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/yyb-wine11-bridge.XXXXXX")"
trap 'rm -rf "$BUILD_DIR"' EXIT

[[ -x "$RUNTIME_HOME/bin/highball" ]] || { echo "缺少 $RUNTIME_HOME/bin/highball" >&2; exit 1; }
[[ -f "$RUNTIME_HOME/bottles/FH6-Clean/bottle.json" ]] || { echo "缺少 FH6-Clean 容器" >&2; exit 1; }
[[ -f "$APPS_DB" ]] || { echo "缺少应用宝 apps.db" >&2; exit 1; }
[[ -x "$MINGW" ]] || { echo "缺少 MinGW-w64 编译器" >&2; exit 1; }

TARGETS=(
  'EA|YYBEA11Bridge|应用宝 EA Wine 11桥接器|YYBEA11Launcher.exe|yybea11|EA App|C:\Program Files\Electronic Arts\EA Desktop\EA Desktop\EADesktop.exe'
  'Epic|YYBEpic11Bridge|应用宝 Epic Wine 11桥接器|YYBEpic11Launcher.exe|yybepic11|Epic Games|C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe'
  'Rockstar|YYBRockstar11Bridge|应用宝 Rockstar Wine 11桥接器|YYBRockstar11Launcher.exe|yybrockstar11|Rockstar Games Launcher|C:\Program Files\Rockstar Games\Launcher\Launcher.exe'
  'Fever|YYBFever11Bridge|应用宝网易 Wine 11桥接器|YYBFever11Launcher.exe|yybfever11|Fever Games|C:\Program Files\FeverGames\FeverGamesLauncher.exe'
  'Sky|YYBSky11Bridge|应用宝光遇 Wine 11桥接器|YYBSky11Launcher.exe|yybsky11||C:\windows\system32\start.exe'
)

selected=("$@")
(( $# )) || selected=(EA Epic Rockstar)
plan=()
for requested in "${selected[@]}"; do
  matched=
  for target in "${TARGETS[@]}"; do
    if [[ "${target%%|*}" == "$requested" ]]; then
      matched="$target"
      break
    fi
  done
  [[ -n "$matched" ]] || { echo "未知入口：$requested" >&2; exit 1; }
  plan+=("$matched")
done

runtime_real="$(cd "$RUNTIME_HOME" && pwd -P)"
hb() { (cd "$runtime_real" && HIGHBALL_HOME="$runtime_real" ./bin/highball "$@"); }

disable_wine_media() {
  local bottle="$1"
  shift
  local exe
  for exe in "$@"; do
    hb run "$bottle" reg -- add "HKCU\\Software\\Wine\\AppDefaults\\$exe\\DllOverrides" \
      /v winegstreamer /t REG_SZ /d "" /f
  done
}

resolve_windows_path() {
  local key="$1" windows_path="$2" relative
  relative="${windows_path#C:\\}"
  relative="${relative//\\//}"
  if [[ -f "$BOTTLE_DRIVE_C/$relative" ]]; then
    print -r -- "$windows_path"
  elif [[ "$key" == Epic ]]; then
    print -r -- 'C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe'
  elif [[ "$key" == EA ]]; then
    /usr/bin/python3 - "$BOTTLE_DRIVE_C" <<'PY'
from pathlib import Path
import re
import sys

drive = Path(sys.argv[1])
root = drive / "Program Files/Electronic Arts/EA Desktop"
versions = (
    path for path in root.glob("*/EA Desktop/EADesktop.exe")
    if path.is_file() and re.fullmatch(r"\d+(?:\.\d+)+", path.parent.parent.name)
)
latest = max(versions, key=lambda p: tuple(map(int, p.parent.parent.name.split("."))), default=None)
if latest is None:
    sys.exit("找不到已安装的 EA Desktop")
print("C:\\" + str(latest.relative_to(drive)).replace("/", "\\"))
PY
  else
    print -r -- "$windows_path"
  fi
}

for target in "${plan[@]}"; do
  IFS='|' read -r key bridge app_name launcher scheme pin windows_path <<< "$target"
  windows_path="$(resolve_windows_path "$key" "$windows_path")"
  unix_relative="${windows_path#C:\\}"
  unix_relative="${unix_relative//\\//}"
  [[ -f "$BOTTLE_DRIVE_C/$unix_relative" ]] || { echo "容器中缺少 $windows_path" >&2; exit 1; }

done

/usr/bin/swiftc -target "$(/usr/bin/uname -m)-apple-macos14.0" \
  -module-cache-path "$BUILD_DIR/module-cache" \
  "$SCRIPT_DIR/macos/Bridge.swift" -o "$BUILD_DIR/bridge"

if [[ -f "$RUNTIME_HOME/bottles/Sky-NativeTouch/bottle.json" &&
      ( " ${selected[*]} " == *" Fever "* || " ${selected[*]} " == *" Sky "* ) ]]; then
  "$MINGW" -municode -O2 "$SCRIPT_DIR/windows/fever-service.c" -ladvapi32 -o "$BUILD_DIR/fever-service.exe"
fi

for target in "${plan[@]}"; do
  IFS='|' read -r key bridge app_name launcher scheme pin windows_path <<< "$target"
  windows_path="$(resolve_windows_path "$key" "$windows_path")"
  app="$BUILD_DIR/$app_name.app"
  mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
  cp "$BUILD_DIR/bridge" "$app/Contents/MacOS/$bridge"
  native_package=
  icon_exe="${windows_path#C:\\}"
  icon_exe="$BOTTLE_DRIVE_C/${icon_exe//\\//}"
  case "$key" in
    Fever) native_package=com.tencent.macexe.com.fa97cc6f ;;
    Sky)
      native_package=com.tencent.macexe.com.68150014
      icon_exe="$BOTTLE_DRIVE_C/FeverApps/sky/Sky.exe"
      [[ -f "$icon_exe" ]] || { echo "容器中缺少光遇游戏文件" >&2; exit 1; }
      ;;
  esac
  target_package="${native_package:-com.tencent.macexe.com.$scheme}"
  display_name=
  case "$key" in
    EA) display_name="EA App" ;;
    Epic) display_name="Epic Games" ;;
    Rockstar) display_name="Rockstar Games Launcher" ;;
    Fever) display_name="Fever Games launcher" ;;
    Sky) display_name="光·遇" ;;
  esac
  icon_path="$(/usr/bin/python3 "$SCRIPT_DIR/bridge_icons.py" "$APPS_DB" "$native_package" "$icon_exe" \
    "$YYB_ENGINE_HOME/appsdata/$target_package" "$app/Contents/Resources/AppIcon.icns" \
    --fallback-package "$target_package")"
  printf '%s\t%s\n' "$key" "$icon_path" >> "$BUILD_DIR/icons.tsv"
  bottle=FH6-Clean
  case "$key" in
    Fever|Sky)
      if [[ -f "$RUNTIME_HOME/bottles/Sky-NativeTouch/bottle.json" ]]; then
        bottle=Sky-NativeTouch
        cp "$BUILD_DIR/fever-service.exe" "$app/Contents/Resources/"
      fi
      ;;
  esac
  /usr/bin/python3 - "$app/Contents/Info.plist" "$app_name" "$bridge" "$scheme" "$windows_path" "$pin" "$bottle" <<'PY'
import plistlib, sys
path, name, executable, scheme, windows_path, pin, bottle = sys.argv[1:]
data = {
    "CFBundleName": name, "CFBundleDisplayName": name, "CFBundleExecutable": executable,
    "CFBundleIdentifier": f"com.tonytan.yyb.{scheme.removeprefix('yyb')}bridge",
    "CFBundlePackageType": "APPL", "CFBundleVersion": "2", "CFBundleIconFile": "AppIcon.icns",
    "CFBundleURLTypes": [{"CFBundleURLName": name, "CFBundleURLSchemes": [scheme]}],
    "LSMinimumSystemVersion": "14.0", "LSUIElement": True,
    "YYBWindowsExecutable": windows_path, "YYBHighballPin": pin,
    "YYBBridgeLog": f"{scheme}-bridge.log",
}
if bottle != "FH6-Clean":
    data["YYBHighballBottle"] = bottle
    data["YYBFeverServiceMode"] = "sky" if scheme == "yybsky11" else "launcher"
if scheme == "yybsky11":
    data["YYBHighballPin"] = windows_path
    data["YYBWindowsArguments"] = ["fevergames://mygame/?gameId=63&autoRun=1"]
with open(path, "wb") as out:
    plistlib.dump(data, out)
PY
  /usr/bin/codesign --force --sign - "$app"

  "$MINGW" -municode -mwindows \
    "-DYYB_URL=L\"$scheme://launch\"" "-DYYB_TITLE=L\"${pin:-$key}\"" \
    "$SCRIPT_DIR/windows/launcher.c" -o "$BUILD_DIR/$launcher"

  if [[ -n "$pin" ]]; then
    pin_list="$(hb pin list "$bottle")"
    if ! print -r -- "$pin_list" | /usr/bin/grep -Fq "$pin"; then
      hb pin add "$bottle" "$pin" "$windows_path"
    fi
    hb pin set "$bottle" "$pin" renderer dxmt
    hb pin set "$bottle" "$pin" env DXMT_ALLOW_CROSS_PROCESS_SWAPCHAIN=1
    if [[ "$key" == Fever ]]; then
      # A GLib abort in Wine's media module can take the login window down.
      # Keep the override on the launcher and its web subprocess only.
      disable_wine_media "$bottle" FeverGamesInstaller.exe FeverGamesWeb.exe
    fi
  fi

  launcher_dir="$YYB_LAUNCHER_DIR"
  case "$key" in Fever|Sky) launcher_dir="$launcher_dir/$key" ;; esac
  mkdir -p "$BRIDGE_APPS" "$launcher_dir"
  /usr/bin/ditto "$app" "$BRIDGE_APPS/$app_name.app"
  /usr/bin/chflags hidden "$BRIDGE_APPS/$app_name.app"
  "$LSREGISTER" -f "$BRIDGE_APPS/$app_name.app"
  /usr/bin/python3 - "$SCRIPT_DIR" "$target_package" "$icon_path" "$app/Contents/Resources/AppIcon.icns" "$display_name" <<'PY'
from pathlib import Path
import sys

script_dir, package, png, icns, display_name = sys.argv[1:]
sys.path.insert(0, script_dir)
from bridge_icons import refresh_mirror

private = Path.home() / "Library/Application Support/com.tencent.yybmac/Applications"
refresh_mirror(private / f"{package}.app", package, Path(png), Path(icns), display_name, public=False)
refresh_mirror(Path("/Applications/腾讯应用宝") / f"{package}.app",
               package, Path(png), Path(icns), display_name)
PY
  cp "$BUILD_DIR/$launcher" "$launcher_dir/"
done

/usr/bin/python3 - "$BUILD_DIR/icons.tsv" "$BUILD_DIR/icons.json" <<'PY'
import json
from pathlib import Path
import sys

icons = dict(line.split("\t", 1) for line in Path(sys.argv[1]).read_text().splitlines())
Path(sys.argv[2]).write_text(json.dumps(icons))
PY
/usr/bin/python3 "$SCRIPT_DIR/install_apps_db.py" --icons "$BUILD_DIR/icons.json" \
  "$APPS_DB" "${selected[@]}"
echo "已安装 Wine 11 入口：${(j:、:)selected}"
