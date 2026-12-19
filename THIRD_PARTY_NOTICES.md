# 第三方声明

本仓库收录 **Surfing 模块源码快照**、独立的 **dandan Sing-box 管理** 应用与已适配的 Android root 部署脚本。项目源码采用 **GPL-3.0-only**，完整条款见 [LICENSE](LICENSE)。原作者和第三方组件的权利声明继续保留。

## Surfing 与 mihomo 生态

- Surfing 原作者：**GitMetaio**；[原仓库](https://github.com/GitMetaio/Surfing)、[本次来源提交](https://github.com/GitMetaio/Surfing/tree/a0ee0a93641ddb9ad629ee891d9e695ad5e7a93c)、[该提交 GPLv3 许可证](https://github.com/GitMetaio/Surfing/blob/a0ee0a93641ddb9ad629ee891d9e695ad5e7a93c/LICENSE)。保留本地 v7.10.0 发行包中的模块脚本、版本与作者信息，另补固定提交的构建 / CI 参考。文件来源、修改类型及 SHA-256 见 [来源清单](surfing/SOURCE_MANIFEST.json)。
- 原构建脚本位于 [upstream-reference/build.sh](surfing/upstream-reference/build.sh)，仅作上游参考。它下载成品，不是 mihomo、SurfingTile 或 Zashboard 的源码编译脚本；其 latest / master 依赖没有被固定，也没有摘要校验。原 CI 位于 `surfing/.github/workflows/`，未在本仓库根目录启用。
- 原 Surfing 依赖 [mihomo](https://github.com/MetaCubeX/mihomo)、[BusyBox](https://busybox.net/)、[curl](https://curl.se/)、[Zashboard](https://github.com/Zephyruso/zashboard) 等项目。原构建脚本中的 Android curl 下载项目为 [Zackptg5/Cross-Compiled-Binaries-Android](https://github.com/Zackptg5/Cross-Compiled-Binaries-Android)。这些依赖的二进制和开发源码均不包含在本次源码快照中，各自适用上游许可。
- 本地 SurfingTile 只有 APK，没有 Android 开发工程；本地 Zash 只有已编译 JS / CSS / 字体等资源，没有对应前端开发工程。未将它们作为原创源码分发，也不声称能够从本仓库完整复现这些成品。
- Surfing 的规则 / 地理数据库没有打包，模板保留原有公开下载地址。具体提供方与许可应按模板 URL 对应上游核对；根目录 GPL 不改变第三方数据、字体、图片或其他资产的许可。

`surfing/` 保留的 `module.prop` 和 `Surfing.json` 仍指向原上游更新渠道；它们不代表 dandan 分支已经建立独立更新发布服务。

新增的 [电脑端安装器](scripts/install_surfing.py) 使用 Python 标准库，在用户电脑上取得官方 v7.10.0 成品作为运行依赖。依赖不嵌入公开源码 ZIP。自动安装模式仅在本地组装产物中修改原安装器的交互选择：中文、不挂载 hosts；公开原脚本和来源哈希保持不变，可用 `--interactive-module` 保留原交互。私人产物不应上传本仓库；若另行分发含第三方二进制的完整模块，需要自行核对这些组件的许可与对应源码义务。

## sing-box

sing-box 由 SagerNet 及其贡献者开发，是本项目管理的第三方核心，不是本项目原创。本仓库**没有分发 sing-box 核心二进制，也没有包含其完整对应源码**；部署者需要自行从官方取得并核验核心。

本次适配基线为 **v1.14.10**：

- [官方 Release 与下载资产](https://github.com/SagerNet/sing-box/releases/tag/v1.14.10)
- [该版本官方源码](https://github.com/SagerNet/sing-box/tree/v1.14.10)
- [该版本官方许可证原文](https://github.com/SagerNet/sing-box/blob/v1.14.10/LICENSE)

上游 sing-box 按其 GPLv3 许可证提供；权利声明、适用条款及依赖的声明应以对应版本官方文件为准。根目录的本项目许可证并不意味着 sing-box 的源码已包含在本仓库。若后续发布者另行分发核心二进制，应另行履行适用的许可证、声明与对应源码提供义务，不能仅依赖这里的链接代替自己的合规安排。

## Android 与构建工具

Android 平台 API、系统 WebView、Android SDK、JDK、Python 与 Bash 是运行或构建环境，分别受其自身许可证和条款约束。本项目不将这些环境组件的完整发行包作为仓库内容再分发。管理页面保存在 APK 本地，不需要从 CDN 加载前端库。

## 公开规则集与外部服务

独立 sing-box 配置模板保留 6 个来自 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) 的公开远程 rule-set URL，经 `testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@sing/…` 访问。规则集本体未打包；URL 的保留用于说明分流配置。

规则内容归各自权利人所有，许可证及使用条件由上游规定，请核对上游仓库与模板中的实际 URL。不能把规则数据当作本项目原创。保留 URL 不代表本项目拥有、背书或保证这些外部资源，也不表示相应规则集数据已经完整收录在本仓库。

本仓库不包含真实节点、订阅凭据、第三方代理服务账户、第三方 APK、第三方核心二进制、运行缓存或发布签名私钥。
