# 独立 sing-box 首次部署

本文提供 Android root / arm64 的手动部署步骤。请逐步核对后自行执行；这些示例不表示已对你的手机执行 ADB 操作。APK 只是已有服务的管理入口，第一次部署需要你准备核心与自己的合法节点。

目标基线为 sing-box **1.14.10**；历史验证设备为 Pixel 7、Android 17、Magisk 31.1。其他系统、内核与设备可能需要适配。

## 1. 准备与备份

电脑需要 ADB、Python 3；手机需要 Android arm64、可用的 root 与 Magisk `service.d` 支持。开启 USB 调试并在手机确认连接授权。在仓库根目录的终端中设置：

```bash
export ANDROID_SERIAL='<你的序列号>'
adb get-state
adb shell 'su -c "id"'
```

`adb` 自动识别 `ANDROID_SERIAL`，不要把真实序列号提交到仓库。如无法取得 root，先解决授权再继续。

**先备份既有部署，再停用冲突代理模块及其正在运行的核心。** 备份需覆盖原配置、二进制、控制与开机脚本；备份含节点或 API secret，应放在受保护的位置。使用 Magisk 停用原代理模块，并按其文档停止服务；仅禁用模块不一定立即停止已运行进程。不要让其他 VPN/TUN、clash、mihomo 或 sing-box 核心与本服务同时抢占网络。脚本会拒绝在已启用的 Surfing、box4 模块或其他代理核心存在时启动，但这不代替人工检查所有冲突。

先检查目标是否已有内容：

```bash
adb shell 'su -c "ls -ld /data/adb/singbox-root /data/adb/service.d/singbox-root-service.sh"'
```

首次安装时路径不存在是正常现象。若已有部署，**不要直接覆盖后续文件**。以下仅为手机内备份示例，先自行将 `before-install` 改为本次唯一标记，确认空间与目标路径；命令拒绝复用已有备份目录：

```bash
adb shell 'su -c "test ! -e /data/adb/dandan-backup-before-install && mkdir -m 700 /data/adb/dandan-backup-before-install"'
adb shell 'su -c "cp -a /data/adb/singbox-root /data/adb/dandan-backup-before-install/"'
# 仅在原开机入口存在时备份：
adb shell 'su -c "cp -a /data/adb/service.d/singbox-root-service.sh /data/adb/dandan-backup-before-install/"'
```

不存在的源文件会使对应备份命令失败；不要忽略其他失败。核对备份完整后，若原部署正是此控制脚本，再执行原脚本 `disable` 停止它。其他部署按其自身流程停止。本文不自动删除旧部署。

## 2. 获取并核验官方核心

打开 [sing-box v1.14.10 官方 Release](https://github.com/SagerNet/sing-box/releases/tag/v1.14.10)，下载 Android arm64 压缩包 `sing-box-1.14.10-android-arm64.tar.gz`。该资源在 [GitHub Releases API](https://api.github.com/repos/SagerNet/sing-box/releases/tags/v1.14.10) 中的 `digest` 为：

```text
sha256:f0ba978bec169b8b1672c5c184915cf56de5f74507198c539866fe85048f0386
```

在电脑上计算压缩包 SHA-256（macOS 可用 `shasum -a 256 <压缩包路径>`，Linux 可用 `sha256sum <压缩包路径>`），与上述值及官方 API 当前记录核对；不一致即停止。此值仅适用于上述精确版本与架构。核对后解压，只取其中的 `sing-box` 可执行文件。设置本地路径：

```bash
export SING_BOX_BINARY='<解压目录>/sing-box'
```

本仓库不捆绑核心。官方 [对应版本源码](https://github.com/SagerNet/sing-box/tree/v1.14.10)与 [许可证](https://github.com/SagerNet/sing-box/blob/v1.14.10/LICENSE)由上游提供，完整说明见 [第三方声明](../THIRD_PARTY_NOTICES.md)。

## 3. 填写节点并生成私有配置

```bash
cp device-setup/config.example.json device-setup/config.private.json
```

用编辑器打开 `device-setup/config.private.json`，把 Trojan 示例的 `example.invalid` 域名、`REPLACE_` 密码以及相关端口、TLS 参数换为你自己合法拥有的 sing-box 节点信息。可添加多个节点，但要同步更新代理组 `outbounds` 中的 tag 引用，避免引用不存在的节点。

模板保留分流规则、公开 rule-set URL、FakeIP 与多个代理组，真实节点已统一替换为示例节点。**模板只用于编辑和语法验证，默认不能真实代理上网。** 不要把示例当作可用订阅或节点。

生成 Android 适配配置：

```bash
python3 device-setup/prepare_config.py --source device-setup/config.private.json
```

需要排除局域网网段时，例如：

```bash
python3 device-setup/prepare_config.py --source device-setup/config.private.json --lan-exclude 192.168.0.0/16
```

默认输出 `device-setup/config.android.json`，生成随机 API secret；仍有未替换节点时会拒绝生成。已有输出默认不覆盖，确认需要重新生成后加 `--force`；不允许用输出覆盖 source。重新生成会影响 API 认证，更新手机配置后应重新连接 App。

适配器可输入自定义原始配置，但原配置需已有 TUN、节点及分组；它不是任意配置的自动修复器。若存在 `Local-DNS`，会更新其 `routing_mark`。重复适配不会重复插入 DNS 入站和相应规则；本项目模板已按该流程适配。

`config.private.json` 与 `config.android.json` 已纳入 Git 忽略。忽略规则不会撤回已经提交的文件，分享前仍需人工检查。生成配置、备份和运行日志均应视为私密文件。

## 4. 暂存并先做核心检查

在手机普通 ADB shell 可写的目录建立权限为 700 的暂存目录；如果同名目录已存在，先检查其中内容和来源，不要盲目覆盖：

```bash
adb shell 'mkdir -p /data/local/tmp/dandan-singbox-staging && chmod 700 /data/local/tmp/dandan-singbox-staging'
adb push "$SING_BOX_BINARY" /data/local/tmp/dandan-singbox-staging/sing-box
adb push device-setup/config.android.json /data/local/tmp/dandan-singbox-staging/config.json
adb push device-setup/singboxctl.sh /data/local/tmp/dandan-singbox-staging/singboxctl.sh
adb push device-setup/singbox-root-service.sh /data/local/tmp/dandan-singbox-staging/singbox-root-service.sh
adb shell 'chmod 700 /data/local/tmp/dandan-singbox-staging/sing-box /data/local/tmp/dandan-singbox-staging/singboxctl.sh /data/local/tmp/dandan-singbox-staging/singbox-root-service.sh && chmod 600 /data/local/tmp/dandan-singbox-staging/config.json'
adb shell 'su -c "/data/local/tmp/dandan-singbox-staging/sing-box version"'
adb shell 'su -c "/data/local/tmp/dandan-singbox-staging/sing-box check -c /data/local/tmp/dandan-singbox-staging/config.json"'
```

确认版本为 1.14.10 且 `check` 成功再继续。`check` 检查配置，不证明节点有效、网络可达或分流符合预期；错误时先修正，不要尝试跳过检查直接联网。

## 5. 安装文件，暂不安装开机入口

完成备份、停止冲突服务且确认目标允许写入后执行。先放置 `disable` 标记，避免已有开机入口意外启动；此标记本身不会停止正在运行的旧进程，因此上一节的停止检查不可省略。

```bash
adb shell 'su -c "mkdir -p /data/adb/singbox-root/run && chmod 700 /data/adb/singbox-root /data/adb/singbox-root/run && touch /data/adb/singbox-root/disable && chmod 600 /data/adb/singbox-root/disable"'
adb shell 'su -c "cp /data/local/tmp/dandan-singbox-staging/sing-box /data/adb/singbox-root/sing-box && cp /data/local/tmp/dandan-singbox-staging/singboxctl.sh /data/adb/singbox-root/singboxctl.sh && cp /data/local/tmp/dandan-singbox-staging/config.json /data/adb/singbox-root/config.json && chmod 700 /data/adb/singbox-root/sing-box /data/adb/singbox-root/singboxctl.sh && chmod 600 /data/adb/singbox-root/config.json"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh check"'
```

所有步骤成功后，先核对暂存文件的精确路径，再删除暂存的真实配置：

```bash
adb shell 'ls -ld /data/local/tmp/dandan-singbox-staging && ls -l /data/local/tmp/dandan-singbox-staging/config.json'
# 确认上面的精确路径是本次暂存配置后再执行：
adb shell 'rm /data/local/tmp/dandan-singbox-staging/config.json'
```

不要用递归通配删除代替路径确认。此时保留暂存的开机脚本，待手动联网成功后再复制。

## 6. 手动启动与真实联网验证

以下 `enable` 会真正启动代理并修改手机网络路由和 DNS 规则，请在可自行恢复的环境执行：

```bash
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh enable"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh status"'
```

`status` 返回 PID 表示脚本确认其核心运行，`stopped` 表示未运行，并返回非零退出状态。安装并授权管理 App，查看真实数据，选择你可用的节点；用手机浏览器分别验证普通直连站点、需代理站点和 DNS 解析，再检查你的分流需求。单凭 PID、面板连接或 FakeIP 的 `ping` 结果都不能证明代理成功。

如失败，立即回退停止：

```bash
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh disable"'
```

它设置禁用标记、停止核心并清理本服务网络规则，防止开机入口再次启动。本操作不删除配置或核心，也不会自动重新启用旧模块。按备份和旧部署的流程人工恢复，确认新服务停止后才恢复旧服务。

## 7. 联网成功后再安装开机入口

**仅在第 6 步实际联网验证成功后执行**：

```bash
adb shell 'su -c "mkdir -p /data/adb/service.d && cp /data/local/tmp/dandan-singbox-staging/singbox-root-service.sh /data/adb/service.d/singbox-root-service.sh && chmod 700 /data/adb/service.d/singbox-root-service.sh"'
```

开机入口等待系统启动完成，且只有未设置禁用标记时才调用核心 `start`。`enable` 已解除禁用；以后使用 App「停止」或脚本 `disable` 可阻止下一次开机启动。安装入口不等于已验证完整整机重启，本项目尚未做此项实测。

最后列出本次暂存目录，确认精确文件后清理剩余文件；`rmdir` 只在目录已空时成功：

```bash
adb shell 'ls -la /data/local/tmp/dandan-singbox-staging'
# 确认以下路径均属于本次部署后再执行：
adb shell 'rm /data/local/tmp/dandan-singbox-staging/sing-box /data/local/tmp/dandan-singbox-staging/singboxctl.sh /data/local/tmp/dandan-singbox-staging/singbox-root-service.sh && rmdir /data/local/tmp/dandan-singbox-staging'
```

## 日常控制与恢复

```bash
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh check"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh status"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh restart"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh disable"'
adb shell 'su -c "/data/adb/singbox-root/singboxctl.sh enable"'
```

脚本 `restart` 为停止后调用 `start`，保留已有禁用状态；如处于 disabled，确认需要启动后用 `enable`。App 的「重启」则执行 `stop` 后 `enable`，会解除禁用。关闭或卸载 App 不会停止核心。

服务没有 crash watchdog。核心异常退出时，先核实状态和本地 `run/` 日志，再决定 `restart` 或 `disable`。日志可能含地址及连接信息，不要原样公开。不要在网络异常时反复叠加其他代理或手工全局路由规则。

## DNS 与兼容性边界

- TUN 使用 `singtun0`、路由表 20220，并排除 root UID 0；其他 root 进程也在排除范围内。
- mixed 和 API 只监听回环；API 为 `127.0.0.1:9090`，DNS 入站为 `127.0.0.1:1053`。
- 默认方案针对已测内核，以 IPv4 NAT 接管 DNS 53，以 IPv6 filter 快速拒绝 TCP/UDP 53 请求并促使 IPv4 回退；保留 IPv6 互联网能力，不等于禁用 IPv6。
- root DNS 路径依赖可用 IPv4 DNS；只有 IPv6 DNS、拒绝回退的应用或不同防火墙实现可能不兼容。
- 历史验证涵盖 Pixel 7 / Android 17 / Magisk 31.1、真实联网、App 启停、核心恢复、冷启动与返回前台自动连接。完整整机重启、蜂窝切换、热点、其他机型未测。

应用授权与签名升级见 [应用说明](../manager-apk/README.md)。本目录源码按 [GPL-3.0-only](../LICENSE) 提供。
