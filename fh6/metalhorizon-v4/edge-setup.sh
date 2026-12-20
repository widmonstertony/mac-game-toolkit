# FH6Edge: local MetalFX adapter for the native Xbox FH6 process only.
if [ "${MH_GAME_ID:-fh6}" = fh6 ] && [ "$ROUTE" = native ] &&
   [ "${MH_RENDERER:-}" = d3dmetal ] && [ "${MH_METALFX:-0}" = 1 ] &&
   [ -z "${EDGE_ROOT:-}" ]; then
    edge_home="$HOME/Library/Application Support/MetalHorizon/FH6-Edge"
    if [ -r "$edge_home/Edge.metal" ] && [ -r "$edge_home/fx/aarch64-unix/nvngx.so" ] &&
       [ -r "$edge_home/fx/aarch64-windows/nvngx.dll" ] &&
       [ -f "$edge_home/fx/aarch64-windows/nvngx.dll" ] &&
       [ "$edge_home/fx/aarch64-windows/nvngx.dll" -ef "$MH_D3DMETAL/wine/aarch64-windows/nvngx-on-metalfx.dll" ] &&
       [ "$(cat "$MH_NATIVE/VERSION" 2>/dev/null)" = "3.0.0" ] &&
       [ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$MH_D3DMETAL/external/D3DMetal.framework/Versions/A/Resources/Info.plist" 2>/dev/null)" = "4.0b4" ] &&
       [[ "${MH_PROGRAM_DLLPATH:-}" == forzahorizon6.exe=* ]]; then
        export FH6_EDGE_DIR="$edge_home"
        export MH_PROGRAM_DLLPATH="forzahorizon6.exe=$edge_home/fx:${MH_PROGRAM_DLLPATH#forzahorizon6.exe=}"
        echo "[FH6Edge] v3 route selected, check game.log for repair dispatch"
    else
        echo "[FH6Edge] incompatible or missing component, using stock MetalFX"
    fi
    unset edge_home
fi
