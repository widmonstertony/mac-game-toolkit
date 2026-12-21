# Mac Game Toolkit

## Restore the December 2026 profiles

- [Stellar Blade on Mac Steam with fullscreen trackpad camera control, FSR 4 Full and 2× FSR frame generation](stellar/README.md). [Download the installer](https://github.com/widmonstertony/mac-game-toolkit/releases/download/stellar-steam-v1.0.0/Stellar-Blade-Mac-Steam.zip) and run `stellar/install.command` after preparing Highball r29.
- [Sky China PC with native touch and the NetEase launcher](wine11-shared/SKY.md). Export your private Wine modules before erasing the old Mac.
- [FH6 Xbox with MetalHorizon X 4.0.1, MetalFX upscaling, 2× generation and Edge v4](fh6/metalhorizon-v4/README.md).

These guides are in Chinese. Games, licenses, private runtime modules and accounts stay local.

[Apple Silicon ARM64/FEX + KosmicKrisp setup](fh6/arm64/README.md)

Formerly `sky-yyb-mac-fix`, with its original Sky fixes and Git history preserved.
This repository groups separate Mac gaming tools: Sky China PC in Tencent YYB,
Stellar Blade graphics settings in YYB, and [FH6 FSR presets in Highball](fh6/README.md).
It also preserves the reproducible source for [EA, Epic, and Rockstar entries sharing
one Wine 11 FH6-Clean prefix](wine11-shared/README.md).
The root `install.command` still installs/fixes **Sky only**; it does not install FH6.
FH6 frame generation, fragmented liveries and periodic stutter remain unresolved.

## Sky China PC on macOS through Tencent YYB

An unofficial repair tool that installs and launches the NetEase China PC edition of *Sky: Children of the Light* through Tencent YYB's bundled Windows-game engine on verified M2, M4, and Intel Macs.

It preserves the required Fever Games login flow, enables true Retina backing, repairs per-process DPI awareness and pointer scaling, and applies 60 FPS/no-motion-blur/windowed preferences. The windowed setting keeps the native macOS close, minimize, and fullscreen titlebar controls available. The M2-tested native window fix also removes Fever's unusable hidden top inset while keeping the rendered surface, Wine hit testing, and drag coordinates synchronized; the window can be placed at the top edge and dragged normally without a position watchdog. Verified M2 and M4 systems support hash-pinned `winevulkan.dll` transforms for the original YYB 1.10.41 engine and the later YYB 1.2.3 (Build 690) and 1.2.4 (Build 713) engine packages. After an engine update, the installer also synchronizes the 64-bit engine, `system32`, and game-local copies so an obsolete game-local DLL cannot take precedence. All supported builds apply the same Vulkan interoperability fix: report the feature and desktop-GPU identity required by Sky's startup checks, then remove the unsupported geometry-shader request before `vkCreateDevice` reaches MoltenVK. The original DLL, every replaced instruction sequence, and the transformed result are verified before writing, and the local original is backed up. If a YYB self-update leaves macOS reporting `kLSNoExecutableErr`, the installer backs up and locally re-signs the invalid app and its external service before refreshing LaunchServices. No game, launcher, Wine, token, or copyrighted third-party binary is included.

See the [Chinese README](README.md) for the verified configuration, one-click instructions, limitations, safety notes, and troubleshooting.

Quick start: install and open [Tencent YYB for macOS](https://sj.qq.com/download) once (choose the Apple-silicon Mac build), download this repository, then double-click `install.command`. On M2/M4, open NetEase Fever normally and press **Start Game** for Sky. `launch.command` opens that verified path and targets YYB's canonical per-user Fever bundle so its same-ID `/Applications` mirror is not cold-started as a second instance. After Sky has created its full preferences file, rerun `install.command` with the game closed to make windowed mode the default. On the verified M4 setup, the standalone Launchpad Sky icon is wrapped so it opens or focuses that single Fever instance instead of invoking YYB's broken child shortcut and returning `errCode:-1`; the original executable is backed up and restorable.

On M2/M4, the installer also compiles and locally signs an owner-scoped AppKit hook for Fever. It synchronizes Wine's cached frame through `setFrameAndWineFrame:` and bypasses AppKit menu-bar avoidance only for the real Fever `WineWindow`. The bundled PE helper is built from the included MIT-licensed source; Tencent's installed wineloader is never modified, and only an exact hash-checked private copy is patched for injection.

The binary patch is applied only when the chip is exactly Apple M2 or Apple M4 and the local DLL exactly matches the verified build. M2/M4 variants and unknown YYB engine builds are rejected rather than patched by fixed offset.

On Intel, the same `install.command` automatically uses Tencent's SHA-256-pinned legacy x86_64 engine, installs Windows Steam and Fever Games, enables true Retina rendering, and mirrors installed games into macOS Launchpad. It also installs a native **Windows Games** library app, with launcher/game cards, manual Launchpad sync, and one-click Retina/DPI/60 FPS re-application; its application structure is adapted from the MIT-licensed [Mac Wine Launcher](https://github.com/MrBurge2000/mac-wine-launcher). Native launcher hosts subscribe directly to YYB Wine window events, so games opened inside Steam or Fever acquire their own macOS App/Dock lifecycle without a resident process-polling daemon; file events update newly installed Launchpad entries. Because the legacy engine's Fever download IPC stalls on current macOS, an explicit Sky download click is resumed from NetEase's public official manifest/CDN with bounded manifest retries, resumable transfers, and per-file MD5 verification. No proprietary binary is stored in this repository. MetalFX/frame generation is not available in this Intel engine.

This project is not affiliated with Tencent, NetEase, or thatgamecompany. It does not bypass authentication, anti-cheat, purchases, or server checks. Use your own legitimate account.

## Extra: FH6 graphics presets in Highball

See [fh6/README.md](fh6/README.md) for an independent FSR-upscaling preset,
one-click reconfiguration, output-resolution choices, private backups and undo.
It does not change Sky or Stellar Blade. Frame generation remains experimental;
fragmented liveries and periodic stutter are unresolved, and 60 FPS is not promised.
No proprietary runtime, save or account data is included.

## Extra: shared Wine 11 prefix through Tencent YYB

The source and local installer in [wine11-shared](wine11-shared/README.md) make
EA App, Epic Games Launcher, and Rockstar Games Launcher visible through YYB while
all three run in the same Wine 11 `FH6-Clean` prefix used by FH6. The 7.9 GB local
prefix, third-party programs, accounts, and saves are intentionally not committed.

## Extra: Stellar Blade on Apple M4

If Stellar Blade is already installed through the Windows Steam client inside
YYB, run `python3 stellar_blade_fix.py`. This applies 3840x2160 output and
internal rendering, 2x Retina backing and native Gen4 TAA,
with a 120 FPS cap. Character textures, material quality and skeletal-mesh LOD
are prioritized while expensive environment settings are reduced. Used textures
stay resident and the artificial 8 GiB UE streaming-pool limit is removed. Depth
of field, motion blur, chromatic aberration, and film grain are force-disabled
for a clearer subject. Unlike the earlier profiles, neither Performance
upscaling nor FSR Native AA temporally reconstructs the character. Stellar
Blade forces frame interpolation off when FSR is disabled, so this
clarity-first profile does not claim frame generation.
This clarity-first profile is substantially more GPU-intensive. The script backs
up every changed file and does not alter the Sky Vulkan patch or save data.
