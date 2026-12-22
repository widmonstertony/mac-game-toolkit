# 《剑星》Mac Steam 换机安装

[下载一键安装包](https://github.com/widmonstertony/mac-game-toolkit/releases/download/stellar-steam-v1.0.0/Stellar-Blade-Mac-Steam.zip) · [发布记录](https://github.com/widmonstertony/mac-game-toolkit/releases/tag/stellar-steam-v1.0.0)

一次安装全屏触控板连续转向修复、FSR 4 Full 超分和 OptiScaler FSR 2× 插帧。日常仍从 Mac 版 Steam 的《剑星》原入口启动。此方案只针对 Steam 3489700，不适用于应用宝。

## 新 Mac 首次准备

1. 使用 Apple 芯片 Mac、macOS 26 或更高版本，安装 Xcode 命令行工具（`xcode-select --install`），确保可用原生 `/usr/bin/python3`。主屏输出宽度超过 3840 或高度超过 2160 时，还要选用完整版 Xcode 并安装 Metal Toolchain（`xcodebuild -downloadComponent MetalToolchain`）。
2. 安装 Mac Steam、已购买的《剑星》和 [Proton-ish](https://github.com/MagnusPladsen/Proton-ish)。在 Proton-ish 准备 Highball **x64-crossover26.3-r29**、Rosetta 和 D3DMetal，按提示完成许可。参考机器使用 Proton-ish 1.0.85。
3. 为《剑星》选择该兼容工具，从 Steam 运行一次，进入游戏生成配置。正常退出，等云同步完成，再用 **⌘Q 退出 Steam**。如有外接屏，请先将游戏屏幕设为主屏。

## 一键安装

解压下载包，保留目录结构，双击 **`stellar/install.command`**。等终端显示“安装完成”后，从 Mac Steam 库直接启动《剑星》。无需再建快捷方式，也不用从旧电脑拷贝容器。

安装器自动查找 Steam 游戏库和用户配置，下载约 118 MB 的两个固定版本依赖并校验 SHA-256，在本机编译组件。高分辨率会额外构建两组各 32 个着色器。首次安装需要联网，安装过程中请保持 Steam 关闭。若有多个匹配账户、多个游戏副本或不同版本的同名 DLL，安装器会停止并说明原因。

## 怎么看是否生效

- **视角**　用无边框全屏，选中游戏后朝同一方向反复划动触控板，转向应能持续越过原来的屏幕边缘。切到其他应用后限制会释放。修复使用 Wine 窗口的 AppKit 鼠标限制接口和本游戏的 `MouseWarpOverride=force`。该接口未公开，更新系统或引擎后需要复查。
- **超分**　游戏中保留 DLSS 输入，D3DMetal 的超分请求由 [FSR4Mac crossover-v5.1](https://github.com/UzenUPoZiTiV4ik/fsr4-native-macos/releases/tag/crossover-v5.1) 接管。Full 模式使用上游内部标识 `4.1.1 + exact-fast`。输出按这台 Mac 的主屏 Retina 尺寸生成，关闭动态分辨率和垂直同步，游戏帧率上限设为 120。
- **插帧**　游戏显示 NVIDIA 帧生成 2×，由 [OptiScaler 0.9.4](https://github.com/optiscaler/OptiScaler/releases/tag/v0.9.4) 接受 DLSSG 输入，以 FSR FG 输出。不要再叠加游戏内 AMD 插帧或其他帧生成插件。
- **检查**　进入可操作场景后双击 `stellar/check.command`。它核对安装文件和启动项，并在有记录时列出超分输入输出、替换次数及最近的插帧事件。仅凭安装通过、菜单选项或创建上下文无法确认每帧实际显示次数。标题画面可能关闭插帧。

## 还原和范围

正常退出游戏和 Steam 后，双击 **`stellar/restore.command`**。原组件和改动前的字段保存在本机 `~/Library/Application Support/protonish/backups/stellar-full-51/`。还原前不要删除这个目录。再次运行安装命令会检查现有安装。修改了启动项或替换了受管理的 DLL 时，请按报错核对冲突。需要按新屏幕重新配置时，先还原后安装。

这套配置不迁移存档或登录信息，不附带游戏、引擎、第三方 DLL 或模型。下载缓存位于 `~/Library/Caches/mac-game-toolkit/stellar/`。安装时会清理本游戏内可识别的 r28 旧 NGX 链接，还原时会放回。请勿与旧的单独鼠标安装器同时使用。

参考环境为 M5 Max、macOS 27.3、Highball r29（亦可将 `x64-crossover26.3-r29` 作为指向统一 `x64-crossover26.3-sky-touch` 引擎的轻量软链层，并将 `compatdata/3489700/pfx` 软链到 `FH6-Clean` 共享容器，详见 [wine11-shared/unify_runtime.py](../wine11-shared/unify_runtime.py)），原配置的超分记录为 1736×1133 → 3472×2266。安装和还原另用隔离目录及 r29 测试。其他机型、屏幕和系统版本的性能及兼容性需分别验证。开发者可在本目录运行 `/usr/bin/python3 -B test_install.py` 执行隔离测试。
