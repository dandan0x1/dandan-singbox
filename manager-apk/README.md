# dandan Sing-box 管理：Android 应用

应用显示 **dandan社区版本1.0**，实际 APK 版本 **1.0.1**，包名 `io.local.singboxmanager`。原生 Android Activity 承载仓库内的 WebView 页面，不依赖远程面板或 CDN。

## 安装与授权

先完成 [独立核心首次部署](../device-setup/README.md)。APK 只管理已有服务，不负责部署 sing-box。发布文件为 [singbox-manager-1.0.1.apk](../releases/singbox-manager-1.0.1.apk)。如使用 ADB 安装，在仓库根目录执行：

```bash
export ANDROID_SERIAL='<你的序列号>'
adb install releases/singbox-manager-1.0.1.apk
```

`adb` 自动使用 `ANDROID_SERIAL` 选择设备。只有确认已安装应用与新包签名一致时，升级才使用 `adb install -r`。

在 Magisk「超级用户」页主动允许此应用获取 root，再返回 App。Magisk 31.1 不应按旧流程等待自动 root 弹窗；未授权时可能直接返回 `Permission denied` 或退出码 13。App 提供「打开 Magisk」入口，手机上的授权与身份验证需由使用者完成。

## 按钮与服务状态

| 操作 | 实际行为 |
| --- | --- |
| 连接 | 查询已有服务并读取本地 API 认证，加载面板 |
| 冷启动、返回前台 | 自动尝试连接；不会自动启动核心 |
| 启动 | `singboxctl.sh enable`：启动并允许开机入口启动 |
| 停止 | 确认后 `singboxctl.sh disable`：停止并禁止自启 |
| 重启 | 先 `stop` 再 `enable`：重启并允许自启 |
| 关闭、划掉、卸载 App | 独立核心仍可继续运行 |

面板提供状态、流量、连接、代理组、节点选择与测速。只有可选择的 Selector 组可以切换节点；实际可用数据取决于核心 API 与配置。API 访问固定为 `127.0.0.1:9090`，认证只保留在 App 内存中，APK 不携带节点信息。

如显示断开，不代表核心一定停止：root 授权、API 访问或命令后续步骤失败也可能导致显示断开。先重新连接，再用控制脚本 `status` 核实。

## 源码与构建环境

本目录包含 `src/`、`assets/`、`res/`、`AndroidManifest.xml`、`build.sh` 与 `.gitignore`；构建直接使用 Android SDK 工具，不使用 Gradle。

需要：

- JDK 17 或更新版本，且 `javac` 支持 `--release 8`。
- Android SDK command-line tools、Build Tools **36.1.0**、平台 **android-36**；ADB 使用 platform-tools。
- Python 3 与 Bash。
- `ANDROID_HOME` 或 `ANDROID_SDK_ROOT` 指向 SDK 安装目录。

在仓库根目录执行：

```bash
export ANDROID_HOME='<你的 Android SDK 目录>'
bash manager-apk/build.sh
```

输出为 `manager-apk/output/singbox-manager-1.0.1.apk`，脚本会完成签名与签名验证。版本号相同不代表签名或文件内容相同，不保证 bit-for-bit 可复现。

## 本地签名与后续升级

首次构建默认新建 `.signing/local-manager.p12` 本地自签名密钥，不包含、也不能恢复发布版原私钥。

| 环境变量 | 默认值 |
| --- | --- |
| `SIGNING_STORE_PASSWORD` | `local-manager-build` |
| `SIGNING_KEY_PASSWORD` | 与 store 口令相同 |
| `SIGNING_KEY_ALIAS` | `local-manager` |

默认口令只是本地构建默认值，不是秘密保护方案。需要自定口令时，在首次构建前通过环境变量设置；对已有签名库必须提供匹配口令与 alias。妥善保存自己的密钥、口令和备份，之后用同一密钥升级，不要提交 `.signing/`。

自建包通常与发布包签名不同，Android 将拒绝直接覆盖。选择之一：调整包标识（applicationId；本项目未使用 Gradle，需同步 Manifest、源码包及构建路径中的相关引用），或先卸载旧 App 再安装自建包。**卸载只移除 App，不删除核心目录，也不会让核心退出。** 如需停止服务，先按「停止」或执行控制脚本 `disable`，不要依赖卸载完成回退。

## 验证边界

历史实机环境为 Pixel 7 / Android 17 / Magisk 31.1 / sing-box 1.14.10，已验证真实面板数据、停止和启动、核心恢复，以及冷启动和返回前台自动连接。完整整机重启、蜂窝切换、热点和其他机型未验证。开机入口与 DNS 限制见 [部署说明](../device-setup/README.md)。

源码许可证为 [GPL-3.0-only](../LICENSE)，第三方核心来源见 [第三方声明](../THIRD_PARTY_NOTICES.md)。
