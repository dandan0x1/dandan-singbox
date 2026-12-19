# Surfing v7.10.0 模块源码

原作者：**GitMetaio**。原项目：**https://github.com/GitMetaio/Surfing**。

对应版本 `v7.10.0 (release-a0ee0a9)` / `versionCode=1656`，固定上游提交为 [a0ee0a93641ddb9ad629ee891d9e695ad5e7a93c](https://github.com/GitMetaio/Surfing/tree/a0ee0a93641ddb9ad629ee891d9e695ad5e7a93c)，源码按 [GPLv3](LICENSE) 保留。本文是本次发布补写的使用说明；原说明与构建脚本保存在 [upstream-reference/](upstream-reference/README_CN.md)。

## 这里包含哪些源码

| 路径 | 内容 |
| --- | --- |
| [customize.sh](customize.sh)、[uninstall.sh](uninstall.sh) | 原模块安装和卸载逻辑 |
| [Surfing_service.sh](Surfing_service.sh) | 原开机服务入口和监控逻辑 |
| [box_bll/scripts/](box_bll/scripts/box.service) | 核心启停、透明代理、iptables、网络与文件监控等 Shell 源码 |
| [META-INF/](META-INF/com/google/android/update-binary) | 模块安装入口 |
| [module.prop](module.prop)、[Surfing.json](Surfing.json) | 原作者、版本和上游更新元数据 |
| [config.yaml](box_bll/clash/config.yaml) | 保留原分组与规则结构的脱敏模板，不含可用节点或订阅 |
| [hosts](box_bll/clash/etc/hosts)、[自定义规则](box_bll/clash/etc/自定义规则.list) | 原包中默认 hosts 和公开规则文本 |
| [控制命令说明](docs/control-commands.md) | 原有控制操作文档 |
| [原构建脚本](upstream-reference/build.sh) | 固定上游提交的下载、组装脚本，作为参考存档 |
| `.github/workflows/` | 固定上游 CI 参考；位于子目录，不会作为新仓库根工作流自动启用 |
| `app/version/` | SurfingTile 版本元数据；不是 APK 开发源码 |
| [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) | 文件来源、修改类型及 SHA-256 |

运行依赖没有伪装成源码：原包的 `box_bll/bin/{clash,busybox,curl}` 是预编译 ELF，`SurfingTile.zip` 内是 APK，Zash 目录是编译后的面板资源，`.mrs` / `.mmdb` 是规则或数据库。这些成品及缓存未放进源码目录。当前本地发行包没有 SurfingTile 的 Java / Kotlin 工程或 Zash 的前端开发工程，因此本仓库不能承诺完整复现这些第三方成品。

## 与独立 sing-box 的区别

本模块运行 **Clash / mihomo**，主要数据在 `/data/adb/box_bll/`，模块目录为 `/data/adb/modules/Surfing/`。

仓库另一个 [manager-apk/](../manager-apk/README.md) 是管理 `/data/adb/singbox-root/` 的独立 sing-box App。它不能直接管理本模块。两套服务会竞争路由、DNS 和 API 端口，安装前应停止并禁用另一套服务以及其他冲突代理模块。

## 需要的环境和权限

- 已 root 的 Android 设备，配合 Magisk / KernelSU / APatch；这是原上游支持范围，并非本次在所有组合上重新实测。
- 原构建基线是 Android arm64；核心和 BusyBox 等依赖必须与设备架构匹配。
- 可用的 `iptables`、`ip6tables`、路由与 TUN / TPROXY 等所选代理模式需要的内核能力。
- root 模块管理器的安装与开机执行权限。脚本会写入 `/data/adb/`、运行核心和监控进程、修改路由及防火墙。
- 使用 SurfingTile 时，需单独授予该 App root；原说明要求 Android 10+、系统主用户空间，并需正常工作的 Android System WebView。它与新增的 Sing-box 管理 APK 是不同的 App。
- 使用电脑 ADB 管理时，另需 USB 调试、手机确认电脑授权及 ADB shell 的 `su` 授权。Magisk 31.1 应在「超级用户」页主动允许相应 App，不能依赖自动 root 弹窗。

不需要把 GitHub 密码、节点或 root 凭据交给他人。本地安装不依赖 GitHub 登录。

## 一键安装（推荐首次安装）

自动安装器会在电脑上下载原版运行依赖、使用这里的模块源码组装私人安装包，通过 ADB 调用手机 root 管理器安装。它不会在电脑上编译 mihomo 或 SurfingTile，也不会直接跳过管理器去运行 `customize.sh`。

### 第 1 步：准备电脑和手机

1. 电脑安装 [Python 3.9+](https://www.python.org/downloads/) 和 [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools)。将解压后的 `platform-tools` 加入 PATH，或通过后文 `--adb` 指定 ADB 文件。Windows 可能还需要手机厂商 USB 驱动。
2. 手机应为 **Android 10+、arm64、主用户空间**，已安装并授权 Magisk / KernelSU / APatch。下载源码不能替你解锁 bootloader 或取得 root。
3. 开启开发者选项 → USB 调试，用数据线连接电脑并允许该电脑调试。允许 Shell / ADB 的 `su` 权限；Magisk 31.1 在「超级用户」页主动授权。ADB 授权和 root 授权是两件事。
4. 首次安装环境不能残留其他代理方案。已有服务应先备份、停止，再按其原说明卸载 / 迁移；仅禁用模块仍会触发检查。脚本发现旧数据或冲突代理就停止，不自动删除旧数据或改动正在使用的 sing-box。
5. 下载整个仓库并解压。**不要只下载启动脚本**；保留 `scripts/`、`surfing/` 等目录结构。

### 第 2 步：准备自己的 mihomo 配置

使用符合 **Surfing TPROXY 监听契约的 mihomo YAML**，放在仓库之外，例如个人文档目录。不能使用 sing-box JSON，也不能直接拿任意订阅客户端的配置来安装。推荐从公开的 [config.yaml](box_bll/clash/config.yaml) 开始：填写节点 / 订阅，删除未用示例并同步分组引用，将 secret 改成随机值。API 推荐监听 `127.0.0.1:9090`，不需要局域网共享时保留 `allow-lan: false`。

保留 `mixed-port: 7890`、`redir-port: 7891`、`tproxy-port: 1536`、`dns.enable: true`、`dns.listen: 0.0.0.0:1053`，以及 `tun.enable: false`，与模块 `box.config` 的 TPROXY 模式保持一致。自动安装器只接受这些关键项以明确的 YAML 块映射写出；不支持用别名、合并键或复杂表达式间接定义这些关键项。缺失或不匹配会停止，不能只靠核心语法检查判断路由配置正确。

没有节点或订阅就无法自动生成可用代理。安装器会在手机上调用本次安装包的 mihomo `-t` 检查配置；语法检查不等于订阅服务器可访问、节点可用或分流正确。

不要把私人配置提交 GitHub，也不要把带私人配置的组装 ZIP 发给别人。安装器只在电脑临时目录组装，手机暂存目录在退出时尽力清理；异常断电或强制结束后仍应检查暂存文件。

### 第 3 步：启动并确认

| 系统 | 入口 |
| --- | --- |
| Windows | 双击仓库根目录的 [install-surfing.bat](../install-surfing.bat) |
| macOS | 双击 [install-surfing.command](../install-surfing.command)；无执行权限时使用终端命令 |
| Linux / macOS | 在终端进入仓库根目录，运行下方命令 |

```bash
bash install-surfing.sh
```

按提示输入配置文件路径，检查安装计划并确认。也可从终端明确传入文件：

```bash
python3 scripts/install_surfing.py --config '<自己的 mihomo YAML 文件路径>'
```

脚本依次完成：依赖包下载及版本检查 → 只选模块必需文件并覆盖本仓库源码 → 手机架构 / root / 主用户 / 冲突检查 → 上传临时文件并做核心配置预检 → 调用模块管理器安装 → 核对模块、运行文件和 SurfingTile。

默认自动选择**中文、不挂载 hosts**，不等待音量键；首次安装会安装 SurfingTile。为实现自动选择，脚本仅在私人安装包中精确调整交互函数，公开的原上游 `customize.sh` 保持不变。希望保留原音量键操作时传 `--interactive-module`。

**当前仅支持首次安装**：发现 `/data/adb/box_bll`、已装或待生效 Surfing、已有 SurfingTile APK、独立 `/data/adb/singbox-root` 数据目录或其他代理模块时会停止，包含已禁用但尚未卸载的残留。先备份，按对应方案卸载 / 迁移；工具不提供强制覆盖参数。升级与配置迁移继续使用原管理器流程。安装失败可能已产生部分模块文件；脚本不会假装安装操作具有完整事务回滚能力，先检查手机模块状态再重试。

### 第 4 步：重启并验证

安装结果通过后，按提示手动重启手机并首次解锁。也可显式使用 `--reboot`，成功安装后还需输入 `REBOOT` 确认；它会重启目标手机，别在有未保存工作时使用。

重启后：

1. 在 root 管理器中确认 Surfing 已启用，给 **SurfingTile** App 单独授权 root。
2. 打开 SurfingTile，检查核心和面板，再选择自己的有效节点。
3. 实际测试需要代理的网站、直连网站和 DNS。模板检查通过、文件存在或安装退出码为零，都不等于网络已经验证通过。

新增的 Sing-box 管理 App 不控制 Surfing，无需为了本方案安装它。本轮提供模拟和静态验证；没有在连接的手机上执行安装或重启，也不能据此宣称所有 ROM / 管理器均实测兼容。

### 下载失败、离线使用和常见问题

自动下载只寻找官方 **v7.10.0** 资产，不会静默换到最新的其他版本。GitHub 网络不可达或 API 限流时，自己从 [官方 Releases](https://github.com/GitMetaio/Surfing/releases) 下载 `Surfing_v7.10.0_release.zip`，使用本地文件：

```bash
python3 scripts/install_surfing.py \
  --base-zip '<原版 Surfing_v7.10.0_release.zip 路径>' \
  --config '<自己的 mihomo YAML 文件路径>'
```

如拥有可信 SHA-256，可增加 `--base-sha256 '<64位摘要>'` 校验本地包。自动下载在 GitHub 提供资产 SHA-256 时核对其 digest；版本和文件结构检查不能代替独立来源的真实性验证。原版 ZIP 自带第三方依赖及各自许可，本安装工具并未重新分发这些二进制。

多设备或 ADB 不在 PATH：

```bash
python3 scripts/install_surfing.py \
  --adb '<adb 或 adb.exe 的完整路径>' \
  --serial '<目标设备序列号>' \
  --config '<自己的 mihomo YAML 文件路径>'
```

`unauthorized`：解锁手机并允许 USB 调试；没有设备：换可传输数据的数据线、检查 USB 驱动和调试设置；root 拒绝：在管理器授权 Shell；检测到旧 Surfing / `box_bll`：先备份，按原模块卸载流程处理，勿直接删除未知目录。`--manager magisk` / `ksu` / `apatch` 可显式选择管理器，通常保留自动检测。

仅组装、不连接手机：

```bash
python3 scripts/install_surfing.py --prepare-only \
  --base-zip '<原版 ZIP 路径>' \
  --config '<自己的 mihomo YAML 文件路径>' \
  --output '<仓库外全新的私人安装包 ZIP 路径>'
```

只组装模式可省略 `--config` 以检查打包流程，但产物仍含不可用示例，不代表可联网。`--yes` 跳过电脑终端中的安装确认，适合已核对设备与配置的操作；不会跳过手机 USB / root 授权、版本、配置和冲突检查。

### 如何卸载或回退

保留自己的原始配置。出现问题先在 root 管理器里禁用 Surfing 并重启，恢复不使用该模块的状态；需要卸载时从管理器卸载，确认运行数据与备份的去留，再重启。原卸载脚本会删除 `/data/adb/box_bll/`，并安排在重启解锁后卸载 `com.github.surfing`、`com.surfing.tile`、`com.yadli.surfingtile`、`com.android64bit.web`；提前确认这些应用和配置的备份，不要把模块目录当成备份。无法正常开机时依照当前 root 管理器的安全模式 / 模块禁用恢复说明处理。

原脚本会写入共享的 `/data/adb/box_bll/`，工具不承诺一条命令撤销全部改动。需要恢复独立 sing-box 时，先确认 Surfing 已停止和禁用，再按 [独立部署文档](../device-setup/README.md) 恢复，避免两套服务竞争路由。

### 本次验证范围

30 项离线测试覆盖合成归档、模拟 ADB、配置端口契约、确认拒绝、配置检查失败阻止安装和暂存清理。另已下载官方 v7.10.0 ZIP，核对 GitHub 资产 SHA-256，并在电脑上成功组装 348 个运行文件的私人测试包（随后清理），未执行主机上的 Android 二进制，也未连接手机安装。Windows 批处理入口仅静态检查，尚未在 Windows 环境实际双击验证。POSIX 的 600 / 700 权限在 Windows 上不等同于 NTFS ACL，应使用仅当前用户可访问的目录保存配置和私人产物。

## 手动组装安装（维护者）

**本仓库根目录是源码合集，不是可直接刷入的 Magisk ZIP。** 原安装器要求 BusyBox、mihomo 等成品存在，仅压缩本目录会缺少运行依赖。

### 1. 准备相同版本的官方运行依赖

从 [Surfing 官方 Releases](https://github.com/GitMetaio/Surfing/releases) 找到 `Surfing_v7.10.0_release.zip`，保留来源并核对版本。原安装包自带匹配的核心、BusyBox、curl、面板和 SurfingTile，适合用作本地组装的依赖基底。

以下 Bash 示例在仓库根目录执行。设置你下载的原版文件位置，创建全新的临时工作目录，再解压：

```bash
export SURFING_BASE_ZIP='<替换成官方 Surfing_v7.10.0_release.zip 的绝对路径>'
export SURFING_STAGE="$(mktemp -d)"
unzip "$SURFING_BASE_ZIP" -d "$SURFING_STAGE"
```

确认该目录直接包含 `module.prop`、`customize.sh`、`META-INF/`、`box_bll/`，并检查 `module.prop` 是上述版本。不要使用已经装入个人节点、缓存或备份的旧工作目录。

### 2. 将本仓库的模块源码覆盖到工作副本

依次执行，每一步成功后再继续：

```bash
cp surfing/module.prop surfing/customize.sh surfing/Surfing_service.sh surfing/uninstall.sh "$SURFING_STAGE/"
cp -R surfing/META-INF/. "$SURFING_STAGE/META-INF/"
cp -R surfing/box_bll/. "$SURFING_STAGE/box_bll/"
cp -R surfing/webroot/. "$SURFING_STAGE/webroot/"
```

这会使用本仓库的 Shell 源码与脱敏模板，并保留官方包里的运行依赖。`upstream-reference/`、嵌套 CI 和应用版本元数据无需放入安装包。

### 3. 只在工作副本填写自己的配置

编辑临时目录下的 `box_bll/clash/config.yaml`：

- 将 `example.invalid`、`REPLACE_WITH_YOUR_NODE_PASSWORD` 换成自己的有效节点；或填写自己的订阅 URL，并同步维护代理组的 `use` / `proxies` 引用。三个订阅入口均为不可用示例，不使用的入口应删除并移除引用。
- 将 `REPLACE_WITH_RANDOM_API_SECRET` 换成自己的随机 secret。模板默认只监听 `127.0.0.1:9090`，关闭 LAN 共享，并移除 UI 自动下载地址；本地面板文件由官方基底提供。
- direct / reject / dns 内置出站与原规则分组已保留，不要把它们误当成真实代理节点删除。
- 新增节点应遵循 **mihomo YAML** 格式，不能把独立 sing-box 的 JSON 配置直接复制进来。

真实配置只放在这个私人工作副本，不要回写公开模板或提交到 GitHub。原安装器可能恢复手机上的旧配置和订阅备份，安装时需确认自己选择的是保留还是替换。

### 4. 组装个人安装 ZIP

在同一终端中执行，下列输出含你填写的私人配置，仅供自己安装：

```bash
(
  cd "$SURFING_STAGE" &&
  zip -r "$HOME/Downloads/Surfing-dandan-local.zip" \
    META-INF module.prop customize.sh Surfing_service.sh uninstall.sh \
    box_bll webroot SurfingTile.zip
)
```

输出位置如已存在同名旧 ZIP，请先另选全新的输出文件名，避免 `zip` 更新旧归档时保留已移除的历史文件。该 ZIP 不是公开源码包，勿上传 GitHub。不要把整个开发目录或仓库根目录打包成模块。

### 5. 安装并检查运行

先停止旧代理、备份手机当前配置，再在 Magisk / KernelSU / APatch 中选择上一步个人安装包。原安装器会处理配置备份、依赖文件、开机脚本、hosts 选择及 SurfingTile 安装，按实际安装提示确认。

安装后按原模块要求重启手机，给 SurfingTile 单独授予 root，再打开面板。检查 mihomo 核心与代理组，选择有效节点，用浏览器实际验证直连与代理访问。只有进程或端口存在不能证明节点可用。

模块日常控制见 [控制命令](docs/control-commands.md) 与 [原中文说明](upstream-reference/README_CN.md)。本轮只补齐源码与文档，未在手机执行安装、重启或网络规则变更，也未重新完成 Surfing 整套实机验证。

## 原脚本行为及维护说明

- 保留原作者的 `module.prop` / `Surfing.json` 更新地址；模块管理器检查到的仍是 GitMetaio 上游，不是此分支的独立更新通道。
- 原服务脚本包含在部分 OPPO / OnePlus / realme / OPlus 设备上移除 `fw_INPUT` / `fw_OUTPUT` 中 REJECT 规则的逻辑；核心启动逻辑还会终止占用目标代理端口的进程。这些是原脚本的系统行为，维护前请先读源码。
- 原安装器会把运行配置设置为 `0644`，还可能保留明文订阅备份。不要公开运行目录、缓存、订阅下载文件或备份；源码目录中的忽略规则只防误提交，不保护手机上的文件。
- 上游构建脚本依赖 Linux 工具、Git 和 GitHub API，下载 latest / master 成品并原地修改文件，没有固定所有依赖或核验摘要；原样运行还可能把当前目录的额外文件打包进去。它在此只作参考，不要在含私人配置的大工作区直接执行。
- 后续修改这里列入来源清单的文件时，应同步更新 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 中的哈希和修改说明，再从仓库根目录运行 `python3 scripts/check_release.py`。
