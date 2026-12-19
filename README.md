# dandan Surfing / Sing-box 开源合集

本仓库同时提供 **Surfing v7.10.0 模块的 Shell 源码与脱敏配置**，以及 **独立 sing-box 管理 APK 的完整源码和部署脚本**。

界面标识：**dandan社区版本1.0**。APK 版本：**1.0.1**。包名：`io.local.singboxmanager`。

## 先选择你要使用的方案

| 方案 | 源码入口 | 核心与使用方式 |
| --- | --- | --- |
| 原 Surfing 模块 | [surfing/](surfing/README.md) | 使用 Clash / mihomo；保留原安装、开机服务、网络与路由控制源码，按该目录说明补齐运行依赖 |
| 独立 Sing-box 管理 | [manager-apk/](manager-apk/README.md) + [device-setup/](device-setup/README.md) | 使用官方 sing-box 1.14.10；按本文后面的九步流程部署 |

**两套方案分别使用，不要同时启用。** 新管理 APK 控制的是 `/data/adb/singbox-root/` 下的独立 sing-box，不会控制 `/data/adb/box_bll/` 下的 Surfing / mihomo。此次补齐源码没有把原 Surfing 改造成 sing-box 模块，也没有改动手机当前服务。

Surfing 上游：**https://github.com/GitMetaio/Surfing**。本次来源固定为 [v7.10.0 对应提交 a0ee0a9](https://github.com/GitMetaio/Surfing/tree/a0ee0a93641ddb9ad629ee891d9e695ad5e7a93c)，保留 GitMetaio 作者、GPLv3 许可、版本信息与原始构建 / CI 参考文件。

`surfing/` 是模块源码快照，未附 mihomo、BusyBox、curl 的二进制、SurfingTile APK、Zashboard 构建资源或规则数据库，不能直接把整个本仓库压缩后刷入。它们各自的开发源码也不能由本地发行成品还原；依赖来源、补齐方法、安装步骤及权限见 [Surfing 使用说明](surfing/README.md)。

## Surfing：连接手机，一键安装

电脑安装 **Python 3.9+** 与 [Android Platform Tools / ADB](https://developer.android.com/tools/releases/platform-tools)，把 ADB 加入 PATH。手机需已 root、已安装 Magisk / KernelSU / APatch，且为 Android 10+ arm64 主用户空间。打开 USB 调试、连接数据线，允许电脑调试，并在 root 管理器里允许 Shell / ADB 的超级用户权限。

按 [Surfing 配置要求](surfing/README.md#第-2-步准备自己的-mihomo-配置) 准备自己的 **mihomo YAML**，放在仓库之外。保留模板的 TPROXY / DNS 监听端口与关闭 TUN 的设置；脚本会检查这些约束。示例节点无法上网，sing-box JSON 也不能用于 Surfing。

| 电脑系统 | 启动入口 |
| --- | --- |
| Windows | 双击 [install-surfing.bat](install-surfing.bat) |
| macOS | 双击 [install-surfing.command](install-surfing.command)；若 ZIP 解压后无执行权限，改用下方终端命令 |
| Linux / macOS 终端 | 在仓库根目录运行 `bash install-surfing.sh` |

```bash
bash install-surfing.sh
```

按提示输入自己的配置文件路径并确认安装。脚本会取得官方 v7.10.0 运行依赖、覆盖本仓库模块源码、检查手机/root/冲突、用手机上的 mihomo 校验配置，然后调用模块管理器安装并核对文件。自动安装默认中文、不挂载 hosts，不需要按音量键。完成后按提示重启手机，给 **SurfingTile** 单独授予 root，再打开面板测试自己的节点。

**当前自动安装只支持首次安装。** 检测到已有 Surfing / SurfingTile、`box_bll`、独立 sing-box 数据目录或其他代理模块时会停止，包含已禁用但尚未卸载的残留；不会自动删除旧配置或关闭正在使用的代理。未完成 USB / root 授权、未准备有效节点、尚未重启时，不能仅靠连接数据线就获得可用代理。

下载失败、离线依赖、自定义 ADB 路径、多设备、只组装不安装及卸载回退，见 [完整 Surfing 安装教程](surfing/README.md)。以下章节是另一套独立 sing-box 方案，安装 Surfing 无需继续执行。

## 原项目与本项目的关系

**sing-box 原项目：https://github.com/sagernet/sing-box**

感谢 SagerNet 与 sing-box 的维护者及贡献者。本项目使用官方 sing-box 作为代理核心；核心的网络协议、路由和 DNS 能力来自上游。

独立 sing-box 部分提供 Android 管理界面与配套 root 部署脚本，**不包含 sing-box 核心二进制或完整核心源码，也不提供节点或订阅**。运行时需要自行下载官方核心并填写自己的节点。以下运行环境、权限及九步流程针对该独立方案；Surfing 模块请使用上方单独的说明。

## 运行前需要准备什么

| 项目 | 要求 |
| --- | --- |
| 手机系统 | APK 最低 Android 8.0 / API 26；完整方案目前只在 Pixel 7、Android 17 实测 |
| 手机架构 | 本文部署步骤以 Android arm64 为基线，核心必须与手机架构匹配 |
| root 管理 | 已取得 root 的手机及 Magisk；实测版本为 Magisk 31.1 |
| 系统网络能力 | 可用 TUN、`iptables`、`ip6tables` 与路由命令；不同 ROM、内核可能需要适配 |
| WebView | 可正常工作的 Android System WebView |
| 代理核心 | 官方 sing-box **1.14.10 Android arm64**，不是其他系统或架构的二进制 |
| 节点配置 | 自己可用的 sing-box 节点；模板里的示例不能上网 |
| 电脑 | 以下命令使用 macOS / Linux 的 Bash；准备 Python 3、Android Platform Tools / ADB |
| 编译源码时另需 | JDK 17+、Android SDK command-line tools、Build Tools 36.1.0、Android 36 平台 |

**未 root 的手机不能运行本项目的完整管理和透明代理方案。** 单独安装 APK 不会安装核心，也不会自动完成底层部署。最低 Android 版本只是 APK 安装要求，不代表所有 Android 8.0 以上设备均已验证兼容。其他 root 管理器的授权与开机机制需要自行适配。

## 需要哪些权限

| 权限 / 授权 | 用途 | 如何授予 |
| --- | --- | --- |
| 手机 USB 调试及当前电脑的 ADB 授权 | 传文件、安装 APK、执行部署命令 | 开启开发者选项中的 USB 调试，连接后在手机确认电脑授权 |
| ADB shell 的 `su` / root 授权 | 写入 `/data/adb/`、安装底层服务并检查核心 | 在 Magisk 中允许 Shell / 对应 ADB root 请求，以 `su -c "id"` 确认 |
| 「Sing-box 管理」App 的 `su` / root 授权 | 读取 root 私有 API 认证、启停底层核心、查询服务状态 | 在 Magisk「超级用户」页允许本 App；这与 ADB shell 授权是两回事 |
| Android `INTERNET` 权限 | App 访问手机本机 `127.0.0.1:9090` 管理 API | Manifest 已声明，Android 自动授予，无运行时授权弹窗 |
| Magisk `service.d` 执行能力（可选） | 手机开机后启动已经部署的服务 | 手动联网成功后，再按下文安装开机入口 |

底层核心以 root 身份创建 TUN、调整路由并安装本服务的 DNS 防火墙规则，因此 root 授权是实际运行所必需的。App 没有声明通讯录、短信、定位或共享存储读写权限；本方案使用 root TUN，不通过 Android `VpnService` 的 VPN 授权弹窗运行。

**Magisk 31.1：请提前进入「超级用户」页主动允许 App，不要一直等待自动 root 弹窗。** App 提供「打开 Magisk」入口。未授权时可能出现 `Permission denied` 或退出码 13。

## 一步一步从源码运行

### 第 1 步：取得源码并准备电脑环境

下载本仓库 ZIP 并解压，或使用 Git 克隆你的仓库。在终端进入包含本 README 的项目根目录，后续相对路径均以此为准。

安装 JDK 17+、Python 3 及 [Android SDK command-line tools](https://developer.android.com/tools)。如果已安装 Android Studio，也可以使用其 SDK Manager 安装以下组件。

设置自己的 SDK 目录，下面两个示例选择与你系统匹配的一行：

```bash
# macOS 常见位置：
export ANDROID_HOME="$HOME/Library/Android/sdk"
# Linux 常见位置；按实际安装位置修改后使用：
# export ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
```

确认 `sdkmanager` 已安装到上述目录后安装组件，并按提示阅读、接受 SDK 许可：

```bash
sdkmanager --licenses
sdkmanager "platform-tools" "platforms;android-36" "build-tools;36.1.0"
java -version
javac -version
python3 --version
adb version
```

也可使用 `ANDROID_SDK_ROOT` 指定 SDK 路径。Windows 原生命令提示符不能直接执行这里的 Bash 构建脚本；使用 Linux / WSL 构建环境时，需另行配置对应系统的 SDK 与 ADB 设备连接。

### 第 2 步：编译管理 APK

```bash
bash manager-apk/build.sh
```

成功后生成 `manager-apk/output/singbox-manager-1.0.1.apk`。脚本使用 `aapt2`、`javac`、D8、`zipalign` 和 `apksigner` 完成打包与签名，不依赖 Gradle。

首次构建会在 `manager-apk/.signing/` 创建你自己的签名私钥。保留它，以后用同一私钥升级你的 APK；不要上传到 GitHub。默认口令只用于本地自签名构建，发布签名的环境变量见 [应用构建说明](manager-apk/README.md)。仓库不提供原发布版私钥，因此你的自建 APK 通常不能覆盖已安装的原发布 APK；需先卸载旧 App，或自行完整修改应用包名后并存。卸载 App 不会停止或删除独立核心。

只想使用现成 App 的用户，可以跳过源码编译，改用 [已构建 APK](releases/singbox-manager-1.0.1.apk)，但仍需完成以下核心部署与 root 授权步骤。

### 第 3 步：连接手机，确认 root 并处理旧代理

开启 USB 调试，连接电脑并在手机确认授权。多设备连接时，用你自己的序列号指定目标：

```bash
adb devices
export ANDROID_SERIAL='<替换成你的设备序列号>'
adb get-state
adb shell 'su -c "id"'
adb shell getprop ro.product.cpu.abi
```

root 检查应显示 `uid=0(root)`；本文目标架构为 `arm64-v8a`。ADB shell 可用 root，并不代表 App 已获得 root，后面仍需单独授权。

备份手机已有的代理配置和底层部署，停止旧核心，并停用会冲突的 Surfing、box4 或其他代理模块。模块被禁用不代表其进程立即退出。若手机已有 `/data/adb/singbox-root/`，先完成 [已有部署的备份与停止步骤](device-setup/README.md#1-准备与备份)，确认后再更新，不能直接覆盖正在运行的核心。

### 第 4 步：下载官方 sing-box 核心

从 [官方 v1.14.10 Release](https://github.com/SagerNet/sing-box/releases/tag/v1.14.10) 下载：

```text
sing-box-1.14.10-android-arm64.tar.gz
```

按 [核心下载与 SHA-256 校验说明](device-setup/README.md#2-获取并核验官方核心) 核对文件后解压，设置可执行文件的位置：

```bash
export SING_BOX_BINARY='<替换成解压目录的绝对路径>/sing-box'
```

这是 Android 核心，后续要传到手机执行。不要在电脑上用 macOS / Windows 核心替代手机的 Android 核心。

### 第 5 步：填写自己的节点并生成私有配置

首次创建配置副本：

```bash
cp device-setup/config.example.json device-setup/config.private.json
```

用编辑器打开 `device-setup/config.private.json`，把示例节点中的 `example.invalid`、`REPLACE_WITH_YOUR_NODE_PASSWORD`、端口和 TLS 参数换成自己的节点信息。示例使用 Trojan；若你的节点使用其他协议，应替换为对应的完整 sing-box outbound 定义。修改节点 `tag` 或增加节点时，同时更新各代理组的 `outbounds` 引用。

然后生成手机运行配置：

```bash
python3 device-setup/prepare_config.py --source device-setup/config.private.json
```

输出 `device-setup/config.android.json`，权限为 `600`，并生成随机 API secret。脚本默认拒绝未替换的示例节点，且不覆盖已有输出；确认需要重新生成后加 `--force`。`--allow-example` 仅用于模板语法检查，不会让示例节点变成可用节点。

如果需要追加局域网排除网段，可使用 `--lan-exclude CIDR`。模板已排除常见私有 IPv4 网段，按自己的网络调整。生成器只处理电脑上的文件，不会自动同步到手机。

### 第 6 步：检查配置并部署底层服务

按 [首次部署说明第 4～5 节](device-setup/README.md#4-暂存并先做核心检查) 依次执行传输、权限设置、手机端核心检查和安装命令。该文档给出了完整命令，请逐条确认成功再继续。

最终手机文件布局为：

```text
/data/adb/singbox-root/                 root 私有目录，权限 700
  sing-box                            官方 Android 核心，权限 700
  singboxctl.sh                       本项目控制脚本，权限 700
  config.json                         生成的私有运行配置，权限 600
  disable                             禁用标记，初次安装时创建
  run/                                运行状态和日志
```

必须在手机端先通过检查：

```bash
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh check"'
```

检查成功后，才开始手动启动。`check` 成功只表示核心接受配置，不证明节点能连接或实际分流正确。

### 第 7 步：安装 APK 并单独授予 App root

安装自己编译的 APK：

```bash
adb install -r manager-apk/output/singbox-manager-1.0.1.apk
```

若选择现成发布包，改为：

```bash
adb install -r releases/singbox-manager-1.0.1.apk
```

二者选择一个安装。出现 `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 通常是与手机已有同包名 App 的签名不同，不能通过 `-r` 绕过；按第 2 步的签名说明处理。

打开 Magisk →「超级用户」→ 允许「Sing-box 管理」，再打开 App。必要时通过 App 的「打开 Magisk」入口授权，然后返回 App 或点击「连接」。App 冷启动和返回前台会自动读取服务状态；**自动连接不会替你启动核心**。

### 第 8 步：手动启动，验证真正联网

在 App 点击「启动」，或执行：

```bash
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh enable"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh status"'
```

`status` 输出 PID 表示核心进程在运行。打开管理面板确认核心版本、代理组与连接数据，选择有效节点，再用手机浏览器分别访问直连站点和需要代理的站点，确认 DNS 与分流符合预期。

无法联网时，先停止本服务、回退本服务网络规则：

```bash
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh disable"'
```

之后检查自己手机中的配置和 `run/` 日志。此命令不会自动重新启用其他代理模块。日志可能包含地址与连接信息，分享排错信息前先脱敏。

### 第 9 步：联网成功后再启用开机入口（可选）

确认第 8 步能正常联网，再按 [安装开机入口](device-setup/README.md#7-联网成功后再安装开机入口) 将脚本放入 `/data/adb/service.d/` 并设置权限 `700`。

开机脚本等待系统启动完成；没有 `disable` 标记时才启动核心。不要一开始就依赖开机自启排错。完整整机重启尚未实测，安装了入口不等于已完成重启验证。

## 日常操作

| 操作 | 行为 |
| --- | --- |
| 连接 / App 冷启动 / 返回前台 | 读取已有服务状态与认证、加载面板，不自动启动核心 |
| App「启动」 / 脚本 `enable` | 启动核心并解除禁用，允许已安装的开机入口工作 |
| App「停止」 / 脚本 `disable` | 停止核心，清理本服务规则，并禁止下次开机启动 |
| App「重启」 | `stop` 后 `enable`，会解除禁用 |
| 脚本 `restart` | `stop` 后 `start`，保留禁用状态；已禁用时需用 `enable` |
| 关闭、划掉或卸载 App | 独立核心继续运行；要停止请先使用「停止」或 `disable` |

固定管理 API 为手机本机 `127.0.0.1:9090`，mixed 代理端口为 `127.0.0.1:7890`，DNS 辅助入站为 `127.0.0.1:1053`。API 认证仅在 App 内存中使用，网页面板不接收 secret。保持这些管理接口只监听回环地址。

## 常见问题

- **安装了 APK 但没有数据：** APK 不负责安装核心。先完成底层部署，确认 `check`、`status`，再确认 App 自己的 Magisk 授权。
- **提示 `Permission denied` / 退出码 13：** 检查 Magisk「超级用户」中的 App 授权；ADB shell 的授权不能代替 App 授权。
- **构建提示找不到 SDK 工具：** 检查 `ANDROID_HOME` / `ANDROID_SDK_ROOT`，以及 `build-tools/36.1.0`、`platforms/android-36/android.jar` 是否存在。
- **模板生成失败：** 先替换所有示例节点；如已有输出，确认后加 `--force`。不要用占位节点测试真实联网。
- **核心启动被拒绝：** 检查 Surfing、box4、其他代理核心或 VPN 是否还在运行；停止冲突服务后再尝试。
- **修改电脑配置后手机没变化：** 重新生成私有配置、同步到手机、校验并重启核心；生成器不会自动部署。覆盖手机配置前先停止服务并保留备份，权限保持 `600`。
- **关掉 App 后代理还在：** 这是独立核心的正常行为，用 App「停止」或脚本 `disable` 停止。

## 已验证范围与限制

历史实机验证环境为 **Pixel 7 / Android 17 / Magisk 31.1 / sing-box 1.14.10**。已验证面板真实数据、App 停止与启动、核心恢复、冷启动与返回前台自动连接。完整整机重启、蜂窝网络切换、热点与其他机型尚未验证。

默认 DNS 方案接管 IPv4 的 53 端口请求，快速拒绝 IPv6 TCP/UDP 53 请求以促使回退 IPv4，保留 IPv6 互联网访问。它依赖可用 IPv4 DNS；只有 IPv6 DNS、拒绝回退的环境可能不兼容。App 自带 DoH / DoT 不属于该 53 端口接管范围。

TUN 排除 UID 0，因此其他 root 进程也不经过 TUN。服务没有核心崩溃后的自动重启机制；异常时需要手动 `restart` 或 `disable`。平台专用配置应在 Android 核心上检查，电脑端其他系统的核心可能不支持 `routing_mark` 等选项。

## 目录与隐私

| 路径 | 内容 |
| --- | --- |
| [surfing/](surfing/README.md) | 原 Surfing 模块 Shell 源码、脱敏 YAML、来源清单、构建与 CI 参考 |
| [manager-apk/](manager-apk/README.md) | 管理 APK 源码、资源和构建说明 |
| [device-setup/](device-setup/README.md) | 完整首次部署命令、控制脚本、开机脚本与配置适配器 |
| [config.example.json](device-setup/config.example.json) | 公开配置模板，仅包含占位节点与公开规则集地址 |
| [发布 APK](releases/singbox-manager-1.0.1.apk) / [SHA256SUMS](releases/SHA256SUMS) | 已构建安装包及其 SHA-256 |
| [scripts/check_release.py](scripts/check_release.py) | 公开目录、占位配置、APK 面板和校验值检查 |
| [CHANGELOG.md](CHANGELOG.md) | 版本记录 |

真实节点、订阅地址、API secret、`config.private.json`、`config.android.json`、签名私钥、设备快照和运行日志不应提交到 GitHub。仓库已配置相应忽略规则，但忽略规则不会移除已经提交的历史内容。发布前可以在干净发布目录运行：

```bash
python3 scripts/check_release.py
```

该脚本会将构建目录、私钥目录和私有配置等标记为不适合发布；在日常开发目录已有这些文件时，先整理独立发布副本。脚本不能识别所有可能的秘密信息，仍需核对待提交内容。

## 许可

本项目源码按 **GPL-3.0-only** 提供，完整条款见 [LICENSE](LICENSE)。

sing-box 的版权、许可及贡献归其上游项目；原项目为 **https://github.com/sagernet/sing-box**，本文适配版本的 [源码](https://github.com/SagerNet/sing-box/tree/v1.14.10) 和 [许可证](https://github.com/SagerNet/sing-box/blob/v1.14.10/LICENSE) 请以官方为准。公开规则集来自第三方，本仓库只保留下载地址，不将规则数据或代理核心宣称为原创。详见 [第三方声明](THIRD_PARTY_NOTICES.md)。
