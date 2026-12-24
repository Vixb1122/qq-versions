# AGENTS.md

## Project overview

This repository archives official QQ installers using Python and GitHub Actions. It checks official QQ configuration endpoints, obtains signed download links when required, compares versions with existing GitHub Releases, downloads installers, computes SHA256 hashes, and publishes release assets.

- Python: `3.14` (see `.python-version`)
- Dependency: `httpx` (see `pyproject.toml`)
- Entry point: `main.py`
- CI workflow: `.github/workflows/release.yml` (runs every 6 hours)

## Common commands

```bash
# List available platform identifiers
python main.py --help

# Process all platforms
python main.py

# Process a single platform
python main.py windows-nt
python main.py windows-legacy
python main.py linux
python main.py macos
python main.py android

# Syntax check
python -m py_compile main.py
```

In GitHub Actions, run with `uv run main.py <platform>`.

## Archive rules

Platforms are defined in `PLATFORMS` in `main.py`:

| Platform | Name | Version source | Artifacts |
| --- | --- | --- | --- |
| `windows-nt` | QQ-NT for Windows | `Windows.version` + `Windows.updateDate` | ARM64, x86, x64 exe |
| `windows-legacy` | QQ-Legacy for Windows | Parsed from `Windows.downloadUrl` | exe |
| `linux` | QQ for Linux | `Linux.version` + `Linux.updateDate` | AppImage, deb, rpm, LoongArch; MIPS when matching |
| `macos` | QQ for macOS | Parsed from `macOS.downloadUrl` + `macOS.updateDate` | dmg |
| `android` | QQ for Android | Parsed from `android.x64Link` | x64 apk |

Important conventions:

- For `windows-nt`, `linux`, and `macos`, append `updateDate` in `yyMMdd` format (without hyphens) to the version: `.yyMMdd` for tags and release notes (e.g. `9.9.38.261216`), `_yyMMdd` for artifact filenames (e.g. `QQ_9.9.38_261216_x64.exe`).
- `windows-legacy` extracts the version from the executable URL, e.g. `QQ9.7.25.29417.exe` -> `9.7.25.29417`.
- `android` extracts the version from the APK URL prefix, e.g. `9.5.0.44475_<hash>.apk` -> `9.5.0.44475`.
- For `linux`, only keep links whose URL version matches `Linux.version`. Currently `mipsDownloadUrl` (`3.2.32`) differs from `Linux.version` (`3.2.36`) and is skipped.
- Release tags distinguish platforms: `<platform>-v<version>`. Release titles use `<Name> Version <version>`.
- Artifact filenames do NOT include the platform name. They start with uppercase `QQ_`:
  - With suffix: `QQ_<file_version>_<suffix>` (e.g. `QQ_9.9.38_261216_x64.exe`)
  - Without suffix: `QQ_<file_version><extension>` (e.g. `QQ_9.7.25.29417.exe`, `QQ_7.0.6_261216.dmg`)

## Network and request constraints

Official endpoints:

- Desktop config: `pcConfig.json` under `https://cdn-go.cn/qq-web/im.qq.com_new/latest/rainbow/`
- Mobile config: `mobileConfig.json` under the same base path
- Signing endpoint: `https://im.qq.com/http2rpc/gotrpc/noauth/trpc.qqntv2.urlsign.UrlSign/GetSign`

Keep request headers minimal:

- Config requests need no custom headers.
- `GetSign` requires only `content-type: application/json` and `x-oidb: {"uint32_command":"0x9b8e","uint32_service_type":1}`.
- Download URLs from `qqdl.gtimg.cn` generally require the `GetSign` signed URL. Do not add cookies, referer, origin, or browser fingerprint headers.
- Signed URLs include an expiring `sign` and `t` query parameter; use them immediately for `HEAD` and download.

## Update detection and release flow

`release_exists(platform, version)` checks GitHub for `GET /repos/{repo}/releases/tags/{platform}-v{version}`:

- Repository comes from `GITHUB_REPOSITORY`, falling back to `Vixb1122/qq-versions`.
- `GITHUB_TOKEN` is used as a bearer token when available.
- HTTP 404 means the release is missing and should be built.
- Existing tag means the job skips downloading and outputs `updated=false`.

When building:

1. Resolve version and assets from config.
2. Sign each asset URL and read `Last-Modified` via `HEAD`.
3. Stream download to `build/` and compute SHA256 during download.
4. Write `build/releaseNote.md`.
5. Write `version`, `file_version`, and `updated` to `GITHUB_OUTPUT` when running in Actions.
6. `ncipollo/release-action` uploads `build/QQ_<file_version>*` using the tag/title from the matrix.

## Repository structure

- `main.py`: all archive logic, platform selectors, version parsing, signing, hashing, release note generation.
- `stats.py`: aggregates per-platform total and latest release download counts into `stats.json`.
- `.github/workflows/release.yml`: runs every 6 hours; platform matrix and release upload.
- `.github/workflows/stats.yml`: runs every 3 hours; updates `stats.json` and commits only when download counts change.
- `README.md`, `README.zh-CN.md`: user-facing English and Chinese documentation, with dynamic download badges.
- `pyproject.toml`, `.python-version`: Python project metadata and runtime version.
- `LICENSE`: MIT license.

## Development guidance

- Keep platform-specific differences in `PLATFORMS`; avoid duplicating download/release logic.
- Artifact names must remain platform-neutral; only tags distinguish platforms.
- Avoid downloading multi-GB artifacts just to test parsing. For fast checks, mock `fetch_config`, `release_exists`, `get_signed_link`, `get_last_modified`, and `download_and_hash`, or inspect `resolve_assets(platform)`.
- Do not add unnecessary dependencies; standard library parsing is preferred where sufficient.
- `build/` is gitignored and may contain large files after local verification.
- `build/releaseNote.md` uses a fixed filename; in `all` mode each platform overwrites it, while each GitHub Actions matrix job has its own runner/build directory.
