# Mac Game Toolkit · Mac 游戏兼容与画质工具

## 换机与重装 · 2026-12-22

| 当前可玩方案 | 准备好运行环境后双击 | 日常启动 |
| --- | --- | --- |
| [剑星 · 全屏触控板视角、FSR 4 Full 和 2× 插帧](stellar/README.md) | [下载](https://github.com/widmonstertony/mac-game-toolkit/releases/download/stellar-steam-v1.0.0/Stellar-Blade-Mac-Steam.zip) 后双击 `stellar/install.command` | Mac Steam → 剑星 |
| [光·遇 PC 国服原生触控与网易窗口修复](wine11-shared/SKY.md) | `wine11-shared/restore-sky.command` | 应用宝 → 光·遇 |
| [地平线 6 Xbox 版 MetalFX 超分、2× 插帧和 Edge v4](fh6/metalhorizon-v4/README.md) | `fh6/metalhorizon-v4/install.command` | MetalHorizon X → Play |

**抹盘前请先按光遇教程另存私有引擎模块。** `x64-crossover26.3-sky-touch` 可作为统一 x64 底层引擎供 Highball、Proton-ish（`r29` 软链层）和 MACxus 共享，`FH6-Clean` 可同时作为光·遇 / 网易 / EA / Epic / Rockstar 与 Mac Steam 剑星的共享容器（运行 `/usr/bin/python3 -B wine11-shared/unify_runtime.py` 可一键静态校验）；地平线 6 Xbox 版的 1.0 GB `xbox-highball` 前缀因强校验 `system32` 专用模块与 1809 协议 `wineserver` 仍保持独立。下方保留旧版和其他游戏的入口。

## 其他安装路线

[Apple Silicon ARM64/FEX＋KosmicKrisp 安装](fh6/arm64/README.zh.md)

原 `sky-yyb-mac-fix` 仓库，保留光遇修复与提交历史，并集中收纳 Mac 游戏配置：

- **光遇 PC 国服 / 应用宝**：根目录 `install.command`、`launch.command`，安装与 Retina/窗口坐标修复，教程见下文。
- **剑星 / 应用宝**：`stellar_blade_fix.py`，见下文「附加：Apple M4 上的《剑星》」。
- **FH6 / Highball**：[一键 FSR 超分预设与重配教程](fh6/README.md)，包含备份/撤销及单独标注的实验插帧参数。
- **应用宝共享 Wine 11**：[EA、Epic、Rockstar 共用 FH6-Clean 容器](wine11-shared/README.md)，保留可重建的桥接源码与入口安装脚本。

这些工具的运行环境与验证范围不同。根目录 `install.command` 仍然只负责光遇，不会安装 FH6；FH6 的插帧、碎片涂装和固定卡顿不能当作已经修复。

## 光遇 PC 国服 · macOS 应用宝一键安装/高清修复

让 M2、M4 或 Intel Mac 通过腾讯应用宝自带的 Windows 游戏引擎安装、登录并启动网易《光·遇》PC 国服，同时修复 M2/M4 上的“设备不支持”、协议启动、Retina 模糊、鼠标坐标缩放和旧版 Intel 引擎下载无响应等问题。

> 这是非官方社区兼容工具，与腾讯、网易或 thatgamecompany 无关。它不会绕过登录、反作弊、付费或服务器验证；你仍需使用自己的合法账号扫码登录。

## 已验证环境

- Apple M4，10 核 GPU，16 GB 内存
- macOS 27.0
- 腾讯应用宝 macOS 0.8.0（Build 2140）
- 应用宝 Wine 引擎 1.2.2（Build 683，EngineVersionCode 12241）
- 网易发烧游戏平台 1.18.43.22

- MacBook Pro 13-inch (M2, 2022)，10 核 GPU，16 GB 内存
- macOS 27.0
- 腾讯应用宝 macOS 0.8.0（Build 2140）
- 网易发烧游戏平台 1.18.43.22
- 光遇 PC 国服 `v3_4868_e579d901f2e7c3411dbf9bc551b65546`
- 内置屏幕 Retina 2560×1600

- MacBook Pro 16-inch (Intel, 2019)，Core i9-9980HK、Radeon Pro 5600M
- macOS 26.7
- 腾讯应用宝 macOS 0.6.5（Build 1684）内置 x86_64 Wine 引擎
- 网易发烧游戏平台 1.18.43.22

其他 Retina 机型会按屏幕缩放输出，不会硬编码成 2560×1600。外接非 Retina 屏幕以及未来版本尚未逐台验证。

> **Apple Silicon 支持边界：**M2 与 M4 实机上的应用宝原始 1.10.41 引擎，以及应用宝后来推送的 1.2.3（Build 690）和 1.2.4（Build 713）引擎包，均有各自经过哈希固定的 `winevulkan.dll` 补丁；脚本会同时校验原始 DLL、每段指令和修补结果的 SHA-256。应用宝更新引擎后，脚本还会把游戏目录、`system32` 与引擎目录中的 64 位 DLL 同步为同一构建，避免旧副本被优先加载。它只会在芯片名称精确为 `Apple M2` 或 `Apple M4` 且 DLL 完全匹配时启用。M2 Pro/Max/Ultra、M4 Pro/Max 和未知引擎版本尚未逐台验证，脚本会拒绝对不匹配的 DLL 做固定偏移修改。

## 一键使用

1. 安装并至少打开一次[腾讯应用宝 macOS 版](https://sj.qq.com/download)（下载页选择 **Mac 版 / Apple 芯片**）。
2. 点击本仓库右上角 **Code → Download ZIP**，解压。
3. 双击 `install.command`。
4. 第一次使用时，脚本会从[网易官方接口](https://loadingbaycn.webapp.163.com/app/v1/download_client/windows)取得最新版发烧游戏平台安装器，并交给应用宝安装。按出现的官方界面登录、安装《光·遇》即可；脚本会等待并自动续接高清修复。
5. 以后在 M2/M4 上打开网易发烧游戏平台，再点《光·遇》的“开始游戏”即可；`launch.command` 会自动打开这条已验证链路，并锁定应用宝用户目录中的平台原件，避免同 bundle ID 的 `/Applications` 镜像被同时拉起。在已验证的 M4 环境中，启动台的独立《光·遇》图标也会直接打开或聚焦这个单一平台实例，不再调用会返回 `errCode:-1` 的应用宝子入口。游戏生成完整偏好文件后，安装脚本还会默认关闭游戏内全屏，让 Wine 窗口显示 macOS 标题栏；若首次安装时偏好尚未生成，退出游戏后重跑 `install.command`。

在 M2 实机上，安装脚本还会启用网易平台的原生窗口坐标修复。启动器能贴近屏幕顶端并正常拖动，画面、鼠标点击和 Wine 内部坐标保持一致；不会再出现只移动画面后点击仍停在旧位置，或拖动时上下跳动/闪烁的问题。

若 macOS 首次阻止 `.command`，右键文件 → **打开**。脚本不需要 `sudo`。

也可以在终端执行：

```bash
python3 sky_yyb_fix.py setup --fps 60
```

## 附加：Apple M4 上的《剑星》

若已通过应用宝内的 Windows Steam 安装《剑星》，可运行：

```bash
python3 stellar_blade_fix.py
```

该脚本只修改本机《剑星》与对应应用宝入口：开启 3840×2160 物理输出和内部渲染、Retina 2× 与原生 Gen4 TAA，将帧率上限设为 120。人物使用最高纹理、高材质和最高骨骼网格 LOD，已用贴图保持常驻；环境、阴影、雾与反射仍压到低档或关闭。景深、动态模糊、色差和颗粒会强制关闭，避免人物边缘和衣服细节被二次模糊。它还会绕过容易卡住的启动影片等待，并保留 Steam 启动日志。

这里不再是“1080p 重建成 4K”，也不再让《剑星》的 FSR Native AA 时序通道重新处理人物：游戏以 100% 原生 4K 和 Gen4 TAA 渲染。实测该游戏会在 FSR 关闭时强制关闭帧插值，因此清晰度优先配置不宣称启用帧生成。这个模式对 GPU 的要求明显高于 FSR 性能模式；实际帧率仍随芯片、场景、温度和后台负载变化。运行前会停止应用宝 Wine 会话并备份配置；光遇的 Vulkan 补丁和存档不会被修改。


## 附加：FH6 / Highball 画质重配

基础 M2 上的 FH6 超分设置、一键恢复、轻负载分辨率选项及私人备份/撤销，见 [fh6/README.md](fh6/README.md)。这是一套独立的 Highball 工具，不更改光遇/剑星；FSR 超分可恢复，但实验插帧尚未验证稳定，粉色碎片涂装和每秒卡顿仍未修复，不承诺 60 FPS。

## 附加：应用宝共享 Wine 11 容器

EA App、Epic Games Launcher 与 Rockstar Games Launcher 可通过应用宝入口调用
FH6 使用的同一个 Wine 11 `FH6-Clean` 容器。源码、重装入口和验证边界见
[wine11-shared/README.md](wine11-shared/README.md)。仓库不保存 7.9 GB 的 Wine 前缀、
第三方程序、账号或存档；这些本机数据应由 Time Machine 备份。

## Intel Mac 一键使用

1. 下载并解压本仓库，双击根目录的 `install.command`；脚本会自动识别 Intel。
2. 脚本从腾讯官方地址取得应用宝 0.6.5 安装镜像，验证固定 SHA-256 后，只提取其中的 x86_64 PC 游戏引擎。仓库本身不包含腾讯、网易或 Steam 二进制。
3. Windows 版 Steam 和网易游戏启动器会安装到同一个应用宝 Wine 环境，并在 `/Applications` 生成可被 macOS 启动台识别的 App。
4. 从 Steam 或网易启动器安装的游戏完成落盘后，文件与 Wine 窗口事件会为它生成独立的启动台 App；不再运行每分钟轮询进程的后台扫描器。

安装后还会出现一个原生的“Windows 游戏”App：它集中显示 Windows 版 Steam、网易启动器和自动发现的游戏，并提供手动同步启动台、重新应用 Retina 2×/200% DPI/60 FPS 的按钮。该 GUI 使用 Intel 原生 AppKit，界面结构参考 MIT 许可的 [Mac Wine Launcher](https://github.com/MrBurge2000/mac-wine-launcher)，底层仍使用本项目针对腾讯 YYB 引擎实现的事件和启动适配。

这些 App 使用原生 macOS Dock 宿主：启动后会显示各自图标，按 `Command-Q` 或从 Dock 选择“退出”只会关闭对应的 Windows 启动器/游戏。Steam 与网易的原生宿主直接订阅应用宝 Wine 的窗口事件；从启动器内部打开游戏时，会唤起相应的独立 App，不靠 `ps` 常驻轮询。已经运行的实例也可由同名 App 接管，不会重复启动。光遇尚在运行时会阻止网易 Dock 宿主退出并给出提示，既保留登录票据桥，也不会留下没有 Dock 图标的后台启动器。

Intel 版 Steam 和网易启动器使用真正的 2× Retina 后备缓冲、192 DPI（200%）界面缩放和进程级 DPI 感知，因此窗口保持正常物理大小而不是缩成一半。该旧引擎的网易下载 IPC 在新系统上会卡住；只有当你在启动器中明确点击《光·遇》下载后，工具才会接管请求，从网易公开的官方清单/CDN 断点下载，并逐文件核对网易提供的 MD5。完成后重新打开网易启动器即可。

启动台里的《光·遇》入口会先确保网易登录会话存在，再通过官方 `fevergames://mygame/?gameId=63&autoRun=1` 协议让网易启动器拉起游戏；它不再直接运行 `Sky.exe`，也不绕过登录或反作弊。游戏首次生成完整偏好文件后，下一次启动会自动设为 60 FPS、关闭动态模糊并使用窗口化。Intel 实机验证：从原有入口重开后，左上角的 macOS 红色关闭、黄色最小化、绿色全屏按钮仍在。游戏会把窗口尺寸重置为较小的默认值；本修复保持的是窗口模式，不锁定窗口大小。

Intel 路径可设定原生分辨率和 60 FPS，但当前腾讯 x86_64 引擎不提供可用的 MetalFX 或通用帧生成。因此本项目不会把“超分 + 插帧”伪装成已实现功能；是否有游戏内分辨率缩放取决于游戏自身。

## 它实际修改了什么

- 从网易官方接口动态获取安装包 URL 与 MD5，不在仓库分发任何游戏/启动器二进制。
- 在 M2/M4 上校验应用宝 1.10.41 的 `winevulkan.dll` 后，应用三项已实机验证的互操作补丁：向光遇的启动检查补报 `geometryShader`；将 MoltenVK 暴露的 Apple GPU 身份映射为该版本光遇接受的桌面独显身份；在 `vkCreateDevice` 转交 MoltenVK 前移除底层无法实现的几何着色器请求。当前光遇版本越过检查后不会创建几何着色器管线，因此可正常运行。
- 将应用宝里的光遇入口保持为 `fevergames://mygame/?gameId=63&autoRun=1`，确保先经过发烧游戏平台登录，而不是绕过启动器直接运行 `Sky.exe`。
- 在已验证的 M4 环境中，为启动台的《光·遇》图标安装可恢复的轻量包装；普通点击只打开或聚焦网易平台。常驻修复服务检测到平台已经创建却被 macdrv 拦住的 `sky.exe` 后，会绕过同 bundle ID 的 LaunchServices 歧义，以 YYB 要求的原始 `YYBPackage` 进程身份主动唤醒内部子宿主完成启动握手，不再卡在“加载中/运行中”而没有游戏窗口或返回 `errCode:-1`。
- 开启应用宝 Wine 的 `RetinaMode`，为 `Sky.exe`、FeverGamesLauncher/Web/Installer 设置 Per-Monitor High-DPI 感知。
- 将应用宝保存的发烧平台/光遇缩放比例修正为 Retina 2×，并同步 MMKV CRC32。
- 首次安装尚未存在 Retina MMKV 记录时，主动创建并校验记录，不再静默跳过高清修复。
- 将光遇目标帧率设为 60，关闭动态模糊；即使第一次成功运行尚未生成该项，也会安全补入窗口模式偏好，并明确禁止 Wine 捕获整块显示器，保留正常的 macOS 应用切换与关闭路径。Intel 已实机验证重启后保持；M2/M4 的窗口按钮效果以当前版本继续实机复核。
- 关闭 Wine 的鼠标限制裁剪，避免 Retina 缩放后鼠标坐标与窗口错位。
- 在 M2/M4 上从仓库源码本机编译并签名一个仅作用于网易 `WineWindow` 的窗口 Hook：先通过 Wine 自身的 `setFrameAndWineFrame:` 同步真实窗口与缓存坐标，再只为这个窗口关闭 AppKit 的菜单栏强制避让。注入后只做短暂的初始对齐，不用持续位置看门狗，因此用户拖动窗口时不会被后台逻辑拉回。M2/M4 已实机验证。

工具不会修改 `Sky.exe` 或网易启动器 EXE，也不会分发任何第三方二进制。M2/M4 路径会在本机原地修补经过固定哈希验证的 Wine Vulkan 桥接 DLL；每个目标写入前都会备份，遇到未知版本或任一字节不匹配时会拒绝修改，`restore.command` 可恢复原件。

## 安全与恢复

Apple Silicon 每次修改前会把相关文件备份到：

```text
~/Library/Application Support/SkyYYBMacFix/backups/
```

Intel 的注册表备份保存在：

```text
~/Library/Application Support/YYBIntelLauncher/backups/
```

两种机型都可双击根目录的 `restore.command` 恢复最近一次配置修改；脚本会自动识别架构。备份可能包含本机应用设置，因此权限设为仅当前用户可读，切勿上传。

仓库不采集遥测，也不会读取或输出网易登录 token。建议先阅读脚本；其全部实现只有 Python 标准库。

## 常见问题

### 仍提示“不支持”

M4 的硬件能力足够；问题是光遇的启动检查要求 MoltenVK 当前未完整提供的几何着色器标志，并拒绝 Apple GPU 身份。重跑 `install.command` 会在固定哈希完全匹配时应用与 M2 相同的 Wine Vulkan 互操作补丁；之后从网易发烧游戏平台点“开始游戏”。

M2/M4 上请让应用宝完成 Windows/Wine 引擎初始化，然后退出光遇和网易发烧游戏平台并重跑 `install.command`。应用宝更新可能恢复原版 Vulkan DLL，脚本会在版本仍受支持时重新校验并修补；未知 DLL 会被拒绝。Intel 上直接重跑 `install.command`，它会安全续接已完成的步骤。

### 安装或登录停在 99%

不要直接运行 `Sky.exe`。本工具会恢复 `fevergames://` 协议入口；请让发烧游戏平台保持打开并完成扫码登录。网络与服务器异常不属于本地兼容层问题。

### 从启动台点《光·遇》出现 `errCode:-1`

在已验证的 M4 环境中重跑 `install.command`。修复后的《光·遇》图标会打开或聚焦网易发烧游戏平台；登录后在平台内点“开始游戏”。原始应用宝子入口会单独备份，`restore.command` 可恢复。

### Intel 上点击《光·遇》下载没有反应

请从 macOS 启动台里的“网易游戏启动器”打开并再次点击下载。随启动器启动的后台助手会接管旧引擎无法完成的 IPC 下载；支持断点续传、网易清单 TLS 超时自动重试和逐文件 MD5 校验，完成时会发出系统通知并生成《光·遇》启动台图标。不要直接运行仓库里的下载脚本来绕过这个明确点击动作。

### 启动器或游戏仍然模糊

关闭所有相关窗口后再运行一次 `install.command`。应用宝只有在入口首次启动后才可能生成对应 MMKV Retina 记录，因此第一次安装后重跑一次是安全且幂等的。

### macOS 提示应用宝“可执行文件缺失”

部分应用宝自更新会留下失效的嵌套代码签名，macOS 可能以 `kLSNoExecutableErr` 误报主程序不存在。安装脚本会先完整备份应用宝 App 和外置 `YYBService`，再仅在签名验证失败时从内到外做本机签名、同步后台服务的库验证权限并刷新 LaunchServices。账号和游戏数据均位于 App 包外，不会被修改。

### 光遇重开后没有 macOS 红黄绿窗口按钮

退出《光·遇》和网易平台，重跑 `install.command`。脚本会把游戏已生成的 `kUserPreference_Fullscreen` 偏好设为关闭；如果提示窗口偏好尚未生成，先在游戏图形设置里切换一次“窗口化”，正常退出，再重跑安装脚本。绿色按钮由 macOS 控制，仍可随时切入全屏；游戏重启后窗口大小可能恢复默认，但窗口化设置会保留。

### 网易启动器不能拖到屏幕顶端，或拖动后跳回下方

完全退出网易平台后重跑 `install.command`。成功时修复列表会出现“网易启动器顶部空白、拖拽跳位与点击坐标同步修复”。它修正的是 Wine 的真实窗口坐标，不是只移动屏幕表面；重新打开后画面和点击位置应一致，并可自由拖动。状态检查中的“网易启动器原生窗口坐标”应显示为 `✓`。

### 想用 30 或 120 FPS

```bash
python3 sky_yyb_fix.py fix --fps 30
python3 sky_yyb_fix.py fix --fps 120
```

帧率能否达到目标取决于芯片、温度和场景；Retina 原生输出不等于保证 60 FPS。

## 诊断

```bash
python3 sky_yyb_fix.py status
```

M2/M4 状态输出会同时显示芯片名称、Vulkan 兼容层、网易启动器原生窗口坐标和 DLL 哈希前缀。1.2.4（Build 713）已验证的原版哈希为 `4e110bfec5683750…`，修补后为 `3d47fd2957cdac3f…`。

提交 Issue 时只贴上述状态、Mac 型号、macOS/应用宝/发烧平台版本和报错截图。不要上传 `user.reg`、MMKV、整个 Wine 前缀或任何二维码/账号文件。

## 开发与测试

```bash
python3 -m unittest discover -s tests -v
```

测试使用临时伪造前缀，不接触真实应用宝数据。

## License

[MIT](LICENSE)。本许可证仅覆盖本仓库原创脚本，不覆盖腾讯、网易、thatgamecompany 或其他第三方软件与商标。
