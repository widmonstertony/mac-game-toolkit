#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
YYB_ENGINE_HOME="$HOME/Library/Application Support/com.tencent.yybmac.wine.engine"
RUNTIME_HOME="$YYB_ENGINE_HOME/FH6Runtime"
BOTTLE="${YYB_SKY_BOTTLE:-}"
if [[ -z "$BOTTLE" ]]; then
  if [[ -f "$RUNTIME_HOME/bottles/FH6-Clean/drive_c/FeverApps/sky/Sky.exe" ]]; then
    BOTTLE=FH6-Clean
  elif [[ -f "$RUNTIME_HOME/bottles/Sky-NativeTouch/bottle.json" ]]; then
    BOTTLE=Sky-NativeTouch
  else
    BOTTLE=FH6-Clean
  fi
fi
BOTTLE_DIR="$RUNTIME_HOME/bottles/$BOTTLE"
BOTTLE_DRIVE_C="$BOTTLE_DIR/drive_c"
YYB_LAUNCHER_DIR="$YYB_ENGINE_HOME/wine/drive_c/YYBFH6"
APPS_DB="$YYB_ENGINE_HOME/apps/apps.db"
BRIDGE_APPS="$RUNTIME_HOME/bridges.noindex"
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
MINGW="${YYB_MINGW:-$(command -v x86_64-w64-mingw32-gcc || true)}"

[[ -x "$RUNTIME_HOME/bin/highball" ]] || { echo "缺少 $RUNTIME_HOME/bin/highball" >&2; exit 1; }
[[ -f "$BOTTLE_DIR/bottle.json" ]] || { echo "缺少 $BOTTLE 容器" >&2; exit 1; }
[[ -f "$APPS_DB" ]] || { echo "缺少应用宝 apps.db" >&2; exit 1; }
[[ -x "$MINGW" ]] || { echo "缺少 MinGW-w64 编译器" >&2; exit 1; }
for relative in 'Program Files/FeverGames/FeverGamesLauncher.exe' 'FeverApps/sky/Sky.exe' 'windows/system32/start.exe'; do
  [[ -f "$BOTTLE_DRIVE_C/$relative" ]] || { echo "容器中缺少 $relative" >&2; exit 1; }
done

BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/yyb-wine11-sky.XXXXXX")"
trap 'rm -rf "$BUILD_DIR"' EXIT

runtime_real="$(cd "$RUNTIME_HOME" && pwd -P)"
hb() { (cd "$runtime_real" && HIGHBALL_HOME="$runtime_real" ./bin/highball "$@"); }

/usr/bin/swiftc -target "$(/usr/bin/uname -m)-apple-macos14.0" \
  -module-cache-path "$BUILD_DIR/module-cache" "$SCRIPT_DIR/macos/Bridge.swift" -o "$BUILD_DIR/bridge"
"$MINGW" -municode -O2 "$SCRIPT_DIR/windows/fever-service.c" -ladvapi32 -o "$BUILD_DIR/fever-service.exe"

targets=(
  'Fever|YYBFever11Bridge|应用宝网易 Wine 11桥接器|yybfever11|launcher|fa97cc6f|Fever Games launcher|Program Files/FeverGames/FeverGamesLauncher.exe|C:\Program Files\FeverGames\FeverGamesLauncher.exe'
  'Sky|YYBSky11Bridge|应用宝光遇 Wine 11桥接器|yybsky11|sky|68150014|光·遇|FeverApps/sky/Sky.exe|C:\windows\system32\start.exe'
)

for target in "${targets[@]}"; do
  IFS='|' read -r key bridge app_name scheme mode package_suffix display_name windows_icon windows_exe <<< "$target"
  package="com.tencent.macexe.com.$package_suffix"
  launcher="${bridge%Bridge}Launcher.exe"
  app="$BUILD_DIR/$app_name.app"
  mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
  cp "$BUILD_DIR/bridge" "$app/Contents/MacOS/$bridge"
  cp "$BUILD_DIR/fever-service.exe" "$app/Contents/Resources/"

  icon_path="$(/usr/bin/python3 "$SCRIPT_DIR/bridge_icons.py" "$APPS_DB" "$package" \
    "$BOTTLE_DRIVE_C/$windows_icon" "$YYB_ENGINE_HOME/appsdata/$package" "$app/Contents/Resources/AppIcon.icns")"
  printf '%s\t%s\n' "$key" "$icon_path" >> "$BUILD_DIR/icons.tsv"

  /usr/bin/python3 - "$app/Contents/Info.plist" "$app_name" "$bridge" "$scheme" "$mode" "$windows_exe" "$BOTTLE" <<'PY'
import plistlib
import sys

path, name, executable, scheme, mode, windows_executable, bottle = sys.argv[1:]
data = {
    "CFBundleName": name,
    "CFBundleDisplayName": name,
    "CFBundleExecutable": executable,
    "CFBundleIdentifier": f"com.tonytan.yyb.{scheme.removeprefix('yyb')}bridge",
    "CFBundlePackageType": "APPL",
    "CFBundleVersion": "2",
    "CFBundleIconFile": "AppIcon.icns",
    "CFBundleURLTypes": [{"CFBundleURLName": name, "CFBundleURLSchemes": [scheme]}],
    "LSMinimumSystemVersion": "14.0",
    "LSUIElement": True,
    "YYBWindowsExecutable": windows_executable,
    "YYBBridgeLog": f"{scheme}-bridge.log",
    "YYBHighballBottle": bottle,
    "YYBFeverServiceMode": mode,
}
with open(path, "wb") as handle:
    plistlib.dump(data, handle)
PY
  /usr/bin/codesign --force --sign - "$app"
  "$MINGW" -municode -mwindows "-DYYB_URL=L\"$scheme://launch\"" "-DYYB_TITLE=L\"$key\"" \
    "$SCRIPT_DIR/windows/launcher.c" -o "$BUILD_DIR/$launcher"

  launcher_dir="$YYB_LAUNCHER_DIR/$key"
  # Update the registered bundle in place on pre-noindex installations.
  destination="$BRIDGE_APPS/$app_name.app"
  if [[ -d "$RUNTIME_HOME/bridges/$app_name.app" ]]; then
    [[ ! -d "$destination" ]] || { echo "发现重复桥接器，请先检查 $app_name" >&2; exit 1; }
    destination="$RUNTIME_HOME/bridges/$app_name.app"
  fi
  mkdir -p "$BRIDGE_APPS" "$launcher_dir"
  /usr/bin/ditto "$app" "$destination"
  /usr/bin/chflags hidden "$destination"
  "$LSREGISTER" -f "$destination"
  /usr/bin/python3 - "$SCRIPT_DIR" "$package" "$icon_path" "$app/Contents/Resources/AppIcon.icns" "$display_name" <<'PY'
from pathlib import Path
import sys

script_dir, package, png, icns, display_name = sys.argv[1:]
sys.path.insert(0, script_dir)
from bridge_icons import refresh_mirror

private = Path.home() / "Library/Application Support/com.tencent.yybmac/Applications"
refresh_mirror(private / f"{package}.app", package, Path(png), Path(icns), display_name, public=False)
refresh_mirror(Path("/Applications/腾讯应用宝") / f"{package}.app", package, Path(png), Path(icns), display_name)
PY
  cp "$BUILD_DIR/$launcher" "$launcher_dir/"
done

if [[ "${YYB_SKY_PROFILE:-0}" == 1 ]]; then
  sky_key='HKCU\Software\Wine\AppDefaults\Sky.exe\DllOverrides'
  hb run "$BOTTLE" reg -- add "$sky_key" /v vulkan-1 /t REG_SZ /d native /f
  hb run "$BOTTLE" reg -- add "$sky_key" /v winegstreamer /t REG_SZ /d "" /f
  hb run "$BOTTLE" reg -- add 'HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers' \
    /v 'C:\FeverApps\sky\Sky.exe' /t REG_SZ /d '~ HIGHDPIAWARE' /f
  hb run "$BOTTLE" reg -- add 'HKCU\Software\Wine\Mac Driver' /v RetinaMode /t REG_SZ /d y /f
fi

fever_pin="Fever Games"
if ! hb pin list "$BOTTLE" | /usr/bin/grep -F "$fever_pin" >/dev/null; then
  hb pin add "$BOTTLE" "$fever_pin" 'C:\Program Files\FeverGames\FeverGamesLauncher.exe'
fi
hb pin set "$BOTTLE" "$fever_pin" renderer dxmt
hb pin set "$BOTTLE" "$fever_pin" env DXMT_ALLOW_CROSS_PROCESS_SWAPCHAIN=1
for exe in FeverGamesInstaller.exe FeverGamesWeb.exe; do
  hb run "$BOTTLE" reg -- add "HKCU\\Software\\Wine\\AppDefaults\\$exe\\DllOverrides" /v winegstreamer /t REG_SZ /d "" /f
done

/usr/bin/python3 - "$BUILD_DIR/icons.tsv" "$BUILD_DIR/icons.json" <<'PY'
import json
from pathlib import Path
import sys

icons = dict(line.split("\t", 1) for line in Path(sys.argv[1]).read_text().splitlines())
Path(sys.argv[2]).write_text(json.dumps(icons))
PY
/usr/bin/python3 "$SCRIPT_DIR/install_apps_db.py" "$APPS_DB" --sky-icons "$BUILD_DIR/icons.json"
echo "已安装网易和《光·遇》的 Wine 11 入口。"
