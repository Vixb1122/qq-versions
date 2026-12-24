# QQ Version Archive

[English](README.md) | [简体中文](README.zh-CN.md)

[![Release](https://github.com/Vixb1122/qq-versions/actions/workflows/release.yml/badge.svg)](https://github.com/Vixb1122/qq-versions/actions/workflows/release.yml)

This project uses `GitHub Actions` to automatically check for updates **every 6 hours**, download the latest QQ installers, and publish them to the [Releases](https://github.com/Vixb1122/qq-versions/releases) section of the repository.

Archived platforms:

- QQ-NT for Windows (x86, x64, ARM64) ![Total downloads](https://img.shields.io/badge/dynamic/json?label=QQ-NT%20total&query=$.windows_nt.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![Latest downloads](https://img.shields.io/badge/dynamic/json?label=QQ-NT%20latest&query=$.windows_nt.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ-Legacy for Windows ![Total downloads](https://img.shields.io/badge/dynamic/json?label=QQ-Legacy%20total&query=$.windows_legacy.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![Latest downloads](https://img.shields.io/badge/dynamic/json?label=QQ-Legacy%20latest&query=$.windows_legacy.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ for Linux (AppImage, deb, rpm, LoongArch, MIPS — only links matching `Linux.version`) ![Total downloads](https://img.shields.io/badge/dynamic/json?label=QQ%20Linux%20total&query=$.linux.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![Latest downloads](https://img.shields.io/badge/dynamic/json?label=QQ%20Linux%20latest&query=$.linux.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ for macOS ![Total downloads](https://img.shields.io/badge/dynamic/json?label=QQ%20macOS%20total&query=$.macos.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![Latest downloads](https://img.shields.io/badge/dynamic/json?label=QQ%20macOS%20latest&query=$.macos.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)
- QQ for Android (x64) ![Total downloads](https://img.shields.io/badge/dynamic/json?label=QQ%20Android%20total&query=$.android.total&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=blue) ![Latest downloads](https://img.shields.io/badge/dynamic/json?label=QQ%20Android%20latest&query=$.android.latest&url=https://raw.githubusercontent.com/Vixb1122/qq-versions/main/stats.json&color=brightgreen)

Version information is read from the official QQ configuration files, and download links are signed through the official `GetSign` endpoint before downloading.

Reference project: [wechat-windows-versions](https://github.com/cscnk52/wechat-windows-versions)

Only official release updates are tracked. This project is released under the [MIT License](./LICENSE). The installers belong to their respective owners. This project is for archival purposes only and does not modify any files.
