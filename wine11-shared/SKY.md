# 光·遇 PC 国服 · 应用宝 + 统一 Wine 11 容器（FH6-Clean）

**平时点应用宝里的「光·遇」。** 网易卡片可单独打开启动器。游戏通过网易 `fevergames://` 协议登录、更新。默认使用统一的 `FH6-Clean` 容器（同时支持保留旧版独立 `Sky-NativeTouch` 容器），底层使用 `x64-crossover26.3-sky-touch` 触控引擎。

## 换机前备份一次

仓库保存了四份 [Wine 补丁](README.md#wine-触控补丁)、Vulkan 代理源码、254 个导出项、两张卡片的桥接源码和容器参数。另需私下保存与自己引擎匹配的 12 个文件。**请把导出目录复制到自己的外置盘或私人备份中。只在原电脑上保留一份，抹盘后会丢失。** 不要公开上传这些模块。

在 `wine11-shared` 目录运行以下命令。目标目录必须尚不存在。

```
/usr/bin/python3 sky_engine.py export "$HOME/Documents/Sky-NativeTouch-private"
```

## 在新 Mac 上恢复

1. 安装并打开一次腾讯应用宝，初始化 Wine 环境和应用库，退出应用宝。准备 Xcode、Python 3.9 或更高版本、Highball 及自己已授权的 `x64-crossover26.3-r28` 引擎，位置为 `~/Library/Application Support/Highball`。将 [llvm-mingw 20261006 UCRT macOS universal](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261006) 的内容放到 `~/Tools/llvm-mingw`，确认 `bin/x86_64-w64-mingw32-clang` 可用。也可在终端设置 `YYB_MINGW` 为该编译器的绝对路径。
2. 把私人目录带到新 Mac，在本目录运行下方命令，路径替换成自己的。工具会核验基础文件及定制模块，复制 r28、重建相对链接，保留原引擎。已有匹配引擎可跳过导入。没有私有包时可参考 [四份源码补丁的顺序](README.md#wine-触控补丁) 自行构建，引擎检查只认此次验证过的文件版本，其他构建可单独使用 `install-sky.command` 配置入口。

```
/usr/bin/python3 sky_engine.py import "$HOME/Documents/Sky-NativeTouch-private"
cd "$HOME/Library/Application Support/Highball"
HIGHBALL_HOME="$PWD" ./bin/highball bottle create FH6-Clean --engine x64-crossover26.3-sky-touch --renderer dxmt
```

3. 已有 `FH6-Clean`（或旧版 `Sky-NativeTouch`）容器时跳过创建。在该容器用官方安装程序安装网易发烧游戏和 PC 国服《光·遇》，确保网易服务和协议已注册。使用 `C:\Program Files\FeverGames` 和 `C:\FeverApps\sky`。安装完关闭游戏、网易、Highball 和应用宝。
4. 双击 `restore-sky.command`。它检查引擎和安装位置，自动识别 `FH6-Clean`（或 `Sky-NativeTouch`），合并 `sky-profile.json`，必要时编译并校验 `vulkan-1.dll`，写入容器的注册表配置，重建网易服务助手、应用宝入口与图标。首次缺少 `FH6Runtime` 时会链接至默认 Highball。已经存在其他版本的代理或重复桥接器时会停止，避免覆盖。
5. 从应用宝打开光遇，按网易提示登录。回到本目录运行 `/usr/bin/python3 -B sky_profile.py` 可只读检查引擎、容器、代理、注册表和桥接入口；若已与 Proton-ish《剑星》和 MACxus 共享统一引擎，可运行 `/usr/bin/python3 -B unify_runtime.py` 做全链路校验。检查不会启动游戏，也无法验证账号或云端可用性。

## 本机参数和恢复范围

- 原生 Retina、96 DPI、DXMT、MSync、Windows 10、简体中文、不锁帧。`SKY_NATIVE_RES=0` 关闭旧代理的额外 2× 放大，保留 Wine 原生 Retina，避免鼠标和触控坐标重复缩放。
- Vulkan 代理仅放在光遇目录，沿用 Apple GPU 兼容处理。需要当前触控版 Wine 提供手势支持。网易使用 `DXMT_ALLOW_CROSS_PROCESS_SWAPCHAIN=1`，已有 `bridges` 里的入口原位更新，新增入口放在 `bridges.noindex`。
- 合并设置前会在容器内保存 `sky-backup-*/bottle.json`。应用宝数据库更新前另存 `apps.db.codex-before-launchers-*`。若要完整回退，请在迁移前私下备份现有容器及两个桥接器，以上两个备份不包含注册表、DLL 或桥接程序。工具不会同步账号、存档、游戏文件或其他容器。
