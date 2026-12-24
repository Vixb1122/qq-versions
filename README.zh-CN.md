# QQ 版本存档

[English](README.md) | [简体中文](README.zh-CN.md)

[![Release](https://github.com/Vixb1122/qq-versions/actions/workflows/release.yml/badge.svg)](https://github.com/Vixb1122/qq-versions/actions/workflows/release.yml)
[![Stats](https://github.com/Vixb1122/qq-versions/actions/workflows/stats.yml/badge.svg)](https://github.com/Vixb1122/qq-versions/actions/workflows/stats.yml)

项目使用 `GitHub Actions` **每 6 小时**自动检测更新，下载 QQ 最新版本安装包，并推送至仓库 [Releases](https://github.com/Vixb1122/qq-versions/releases)

存档平台：

- QQ-NT for Windows（x86、x64、ARM64） ![downloads@total](https://img.shields.io/badge/dynamic/json?label=downloads%40total&query=$.windows_nt.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![downloads@latest](https://img.shields.io/badge/dynamic/json?label=downloads%40latest&query=$.windows_nt.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ-Legacy for Windows ![downloads@total](https://img.shields.io/badge/dynamic/json?label=downloads%40total&query=$.windows_legacy.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![downloads@latest](https://img.shields.io/badge/dynamic/json?label=downloads%40latest&query=$.windows_legacy.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ for Linux（AppImage、deb、rpm、LoongArch、MIPS） ![downloads@total](https://img.shields.io/badge/dynamic/json?label=downloads%40total&query=$.linux.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![downloads@latest](https://img.shields.io/badge/dynamic/json?label=downloads%40latest&query=$.linux.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ for macOS ![downloads@total](https://img.shields.io/badge/dynamic/json?label=downloads%40total&query=$.macos.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![downloads@latest](https://img.shields.io/badge/dynamic/json?label=downloads%40latest&query=$.macos.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ for Android（x64） ![downloads@total](https://img.shields.io/badge/dynamic/json?label=downloads%40total&query=$.android.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![downloads@latest](https://img.shields.io/badge/dynamic/json?label=downloads%40latest&query=$.android.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)

版本信息来自 QQ 官方配置文件，下载链接在下载前会通过官方 `GetSign` 接口获取签名。

参考项目：[wechat-windows-versions](https://github.com/cscnk52/wechat-windows-versions)

项目仅抓取官方正式版更新。本项目代码在 [MIT](./LICENSE) 许可证下发布，相关安装包归其原公司所有，本项目仅作存档，不对其做任何更改。
