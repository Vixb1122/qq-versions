# AGENTS.md

## Project overview

This repository archives official QQ-NT for Windows installers using Python and GitHub Actions. It checks the official QQ configuration endpoint, obtains signed download links, compares versions with existing GitHub Releases, downloads installers, computes SHA256 hashes, and publishes release assets.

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

# Syntax check
python -m py_compile main.py
```

In GitHub Actions, run with `uv run main.py <platform>`.

## Archive rules

Platforms are defined in `PLATFORMS` in `main.py`:

| Platform | Name | Version source | Artifacts |
| --- | --- | --- | --- |
| `windows-nt` | QQ-NT for Windows | `Windows.version` + `Windows.updateDate` | ARM64, x86, x64 exe |

Important conventions:

- Append `updateDate` in `yyMMdd` format (without hyphens) to `Windows.version`, e.g. `9.9.38.261216`.
- Release tags are `v<version>` (no platform prefix), e.g. `v9.9.38.261216`. Release titles use `<Name> Version <version>`.
- Artifact filenames do NOT include the platform name. They start with uppercase `QQ_`: `QQ_<version>_<suffix>` (e.g. `QQ_9.9.38.261216_x64.exe`).

## Network and request constraints

Official endpoints:

- Config: `pcConfig.json` under `https://cdn-go.cn/qq-web/im.qq.com_new/latest/rainbow/`
- Signing endpoint: `https://im.qq.com/http2rpc/gotrpc/noauth/trpc.qqntv2.urlsign.UrlSign/GetSign`

Keep request headers minimal:

- Config requests bypass stale `cdn-go.cn` edge caches by resolving `cdn-go.cn.cloud.tc.qq.com` to an IPv4 address and requesting that IP with `Host: cdn-go.cn` and TLS SNI `cdn-go.cn` (as in the Scoop `qq-nt` manifest). Do not add other custom headers.
- `GetSign` requires only `content-type: application/json` and `x-oidb: {"uint32_command":"0x9b8e","uint32_service_type":1}`.
- Download URLs from `qqdl.gtimg.cn` generally require the `GetSign` signed URL. Do not add cookies, referer, origin, or browser fingerprint headers.
- Signed URLs include an expiring `sign` and `t` query parameter; use them immediately for `HEAD` and download.

## Update detection and release flow

`release_exists(version)` checks GitHub for `GET /repos/{repo}/releases/tags/v{version}`:

- Repository comes from `GITHUB_REPOSITORY`, falling back to `Vixb1122/qq-windows-versions`.
- `GITHUB_TOKEN` is used as a bearer token when available.
- HTTP 404 means the release is missing and should be built.
- Existing tag means the job skips downloading and outputs `updated=false`.
- `has_newer_release_date(update_date)` lists releases and compares the config's `updateDate` (as `yyMMdd`) against the date suffix of existing `v<version>` tags. If any tag is newer, the config is considered stale (e.g. expired CDN cache) and the job skips downloading, outputting `updated=false`.

When building:

1. Resolve version and assets from config.
2. Sign each asset URL and read `Last-Modified` via `HEAD`.
3. Stream download to `build/` and compute SHA256 during download.
4. Write `build/releaseNote.md`.
5. Write `version` and `updated` to `GITHUB_OUTPUT` when running in Actions.
6. `ncipollo/release-action` uploads `build/QQ_<version>*` using tag `v<version>` and the title from the matrix.

## Repository structure

- `main.py`: all archive logic, version parsing, signing, hashing, release note generation.
- `.github/workflows/release.yml`: runs every 6 hours; release upload.
- `README.md`, `README.zh-CN.md`: user-facing English and Chinese documentation, with download badges from shields.io GitHub Releases API (total and latest).
- `pyproject.toml`, `.python-version`: Python project metadata and runtime version.
- `LICENSE`: MIT license.

## Development guidance

- Keep platform-specific differences in `PLATFORMS`; avoid duplicating download/release logic.
- Artifact names must remain platform-neutral; tags `v<version>` distinguish releases.
- Avoid downloading multi-GB artifacts just to test parsing. For fast checks, mock `fetch_config`, `release_exists`, `get_signed_link`, `get_last_modified`, and `download_and_hash`, or inspect `resolve_assets(platform)`.
- Do not add unnecessary dependencies; standard library parsing is preferred where sufficient.
- `build/` is gitignored and may contain large files after local verification.
- `build/releaseNote.md` uses a fixed filename; each GitHub Actions run has its own runner/build directory.
