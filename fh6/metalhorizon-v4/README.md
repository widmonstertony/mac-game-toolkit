# 地平线 6 · Xbox 版 MetalHorizon X / MetalFX v4

**已配置好的电脑直接在 MetalHorizon X 点 Play。** 重装或换机时才运行本目录的 `install.command`。不要叠加同仓库的 Steam、Highball、FSR 或旧 Store 测试方案。

这份预设来自 Apple M5 Max、64 GB、macOS 27.3 的可玩环境。保留 MetalFX 超分、2× 帧生成、不锁帧、车辆细节、镜面参数和原有性能显示，关闭光追和 HDR。车身涂装依赖配套引擎和自己的游戏数据。这里不包含车辆、涂装、游戏本体、账号、存档或运行时二进制。

## 换机恢复

1. 在 Apple Silicon Mac 上准备 macOS 27、对应的 Xcode 和命令行工具。安装 [MetalHorizon X 4.0.1](https://github.com/alexandreunitypro/MetalHorizon-FH6-Mac-Launcher/releases) 到 `/Applications` 或 `~/Applications`。使用启动器默认组件目录，准备 Snow Leopard Engine 3.0.0 和 D3DMetal 4.0b4。
2. 在启动器选择已购买的 Xbox / Microsoft Store PC 版 FH6，安装完整游戏，选择 Native 路线、D3DMetal 和 MetalFX。登录自己的微软账号，进入游戏一次，正常退出，等云同步结束，退出启动器。工具从启动器读取游戏目录，需要其下 `.metalhorizon-native` 内唯一的 `UserConfigSelections`，版本 52。
3. 双击本目录 `install.command`。它在本机编译适配器，引用已安装的 MetalFX 组件，在经过版本、签名和原脚本摘要检查的启动器副本中加入路由并做本机临时签名，验证后原子替换原 App。系统可能要求应用管理权限。修改过的 App 使用本机签名，更新、系统授权或登录状态可能需要重新确认。
4. 从原来的 MetalHorizon X 图标启动。引擎偏好会设为自动路线和 FEX，原版 4.0.1 在此配置下走 Native。渲染偏好是启动器全局设置，也可能影响其他游戏。附加修正仅针对 FH6 的 Native + D3DMetal + MetalFX 路径。

默认保留目标电脑的输出尺寸。需要原机 3472×2266 时，确认屏幕支持后在此目录运行 `./install.command --exact-resolution`。仅检查可运行 `/usr/bin/python3 setup.py --check`，退出码 0 表示匹配，2 表示需应用，其他错误表示依赖或版本不符。重复应用相同配置不会再改动文件。

## 如何确认加载

- `launcher.json` 保存 10 项启动器偏好，`graphics.json` 保存 33 个画质选项和 14 项显示、反射和后视镜设置。游戏菜单的 DLSS、帧生成选项通过启动器映射到 MetalFX。配置值不能证明某一帧已经执行。
- 在 `~/Library/Logs/MetalHorizon/game.log` 中查找 `[FH6Edge] first repair dispatch encoded` 或递增的 `correctedPasses`。旧版适配器日志保留 `v3` 字样。v4 指配套的 `Edge.metal`，SHA-256 为 `dd447ebd6fdf66f1abcfc6447eea3bca049ce76e099fb43dfd8c2a78c6be9ead`。
- 这版用场景、深度和运动数据局部处理生成帧，不写原始帧和 UI 输入。不含后续独立光流、抓帧与诊断版本。仍可能出现车尾残影、卡顿或不同硬件上的性能差异。`Bench.mm` 与 `Slope.mm` 仅测试合成场景，无法证明所有实车画面均已修复。

## 回退

安装时打印的 `~/Library/Application Support/MetalHorizon/v4-backup-*` 是本机私有备份。退出游戏和启动器后，可把 `FH6-Edge/enabled` 移到目录外暂停修正。彻底撤销时先把修改后的 App 移出应用程序目录，解压本次备份中的 `original.zip` 放回原位，或安装同版官方原件。仅第一次修改原版 App 时生成此压缩包。按需还原对应的 `UserConfigSelections` 和 `previous.json` 记录的偏好，`null` 表示原先未设置。不要用旧设置覆盖新版本存档。

不要把备份放到公开仓库。升级启动器后先运行检查，工具会拒绝不匹配的脚本、组件和其他版本的 FH6-Edge。
