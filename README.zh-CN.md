# QQ 版本存档

[English](README.md) | [简体中文](README.zh-CN.md)

[![Release](https://github.com/Vixb1122/qq-versions/actions/workflows/release.yml/badge.svg)](https://github.com/Vixb1122/qq-versions/actions/workflows/release.yml)

项目使用 `GitHub Actions` **每 6 小时**自动检测更新，下载 QQ 最新版本安装包，并推送至仓库 [Releases](https://github.com/Vixb1122/qq-versions/releases)

存档平台：

- QQ-NT for Windows（x86、x64、ARM64）
- QQ-Legacy for Windows
- QQ for Linux（AppImage、deb、rpm、LoongArch、MIPS，仅保留与 `Linux.version` 一致的链接）
- QQ for macOS
- QQ for Android（x64）

版本信息来自 QQ 官方配置文件，下载链接在下载前会通过官方 `GetSign` 接口获取签名。

参考项目：[wechat-windows-versions](https://github.com/cscnk52/wechat-windows-versions)

项目仅抓取官方正式版更新。本项目代码在 [MIT](./LICENSE) 许可证下发布，相关安装包归其原公司所有，本项目仅作存档，不对其做任何更改。
