import argparse
import hashlib
import os
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import httpx

PC_CONFIG_URL = (
    "https://qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/pcConfig.json"
)
MOBILE_CONFIG_URL = (
    "https://qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/mobileConfig.json"
)
SIGN_URL = (
    "https://im.qq.com/http2rpc/gotrpc/noauth/trpc.qqntv2.urlsign.UrlSign/GetSign"
)

SIGN_HEADERS = {
    "content-type": "application/json",
    "x-oidb": '{"uint32_command":"0x9b8e","uint32_service_type":1}',
}

DOWNLOAD_ATTEMPTS = 8
REQUEST_ATTEMPTS = 6
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

PLATFORMS = {
    "windows-nt": {
        "name": "QQ-NT for Windows",
        "config_url": PC_CONFIG_URL,
        "version": ("Windows", "version"),
        "update_date": ("Windows", "updateDate"),
        "assets": [
            {"url": ("Windows", "ntDownloadARMUrl"), "suffix": "arm64.exe"},
            {"url": ("Windows", "ntDownloadUrl"), "suffix": "x86.exe"},
            {"url": ("Windows", "ntDownloadX64Url"), "suffix": "x64.exe"},
        ],
    },
    "windows-legacy": {
        "name": "QQ-Legacy for Windows",
        "config_url": PC_CONFIG_URL,
        "version_from_url": True,
        "assets": [
            {"url": ("Windows", "downloadUrl"), "suffix": ""},
        ],
    },
    "linux": {
        "name": "QQ for Linux",
        "config_url": PC_CONFIG_URL,
        "version": ("Linux", "version"),
        "update_date": ("Linux", "updateDate"),
        "match_url_version": True,
        "assets": [
            {
                "url": ("Linux", "x64DownloadUrl", "appimage"),
                "suffix": "x64.AppImage",
            },
            {"url": ("Linux", "x64DownloadUrl", "deb"), "suffix": "x64.deb"},
            {"url": ("Linux", "x64DownloadUrl", "rpm"), "suffix": "x64.rpm"},
            {
                "url": ("Linux", "loongarchDownloadUrl"),
                "suffix": "loongarch64.deb",
            },
            {"url": ("Linux", "mipsDownloadUrl"), "suffix": "mips64el.deb"},
        ],
    },
    "macos": {
        "name": "QQ for macOS",
        "config_url": PC_CONFIG_URL,
        "version_from_url": True,
        "update_date": ("macOS", "updateDate"),
        "assets": [
            {"url": ("macOS", "downloadUrl"), "suffix": ""},
        ],
    },
    "android": {
        "name": "QQ for Android",
        "config_url": MOBILE_CONFIG_URL,
        "version_from_url": True,
        "assets": [
            {"url": ("android", "x64Link"), "suffix": "x64.apk"},
        ],
    },
}

state = {
    "platform": "",
    "version": "",
    "assets": [],
}


def get_by_path(config: dict, path: tuple[str, ...]):
    value = config
    for key in path:
        value = value[key]
    return value


def request_with_retry(method: str, url: str, **kwargs) -> httpx.Response:
    for attempt in range(1, REQUEST_ATTEMPTS + 1):
        try:
            response = httpx.request(method, url, **kwargs)
            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < REQUEST_ATTEMPTS
            ):
                delay = min(2 ** (attempt - 1), 30)
                print(
                    f"{method} {url} returned {response.status_code}; retrying "
                    f"{attempt + 1}/{REQUEST_ATTEMPTS} in {delay}s"
                )
                time.sleep(delay)
                continue
            return response
        except httpx.TransportError as exc:
            if attempt >= REQUEST_ATTEMPTS:
                raise
            delay = min(2 ** (attempt - 1), 30)
            print(
                f"{method} {url} failed ({exc}); retrying "
                f"{attempt + 1}/{REQUEST_ATTEMPTS} in {delay}s"
            )
            time.sleep(delay)
    raise RuntimeError("request retry loop exited unexpectedly")


@lru_cache(maxsize=None)
def fetch_config(config_url: str) -> dict:
    response = request_with_retry("GET", config_url, timeout=30)
    response.raise_for_status()
    return response.json()


def extract_version_from_url(url: str) -> str:
    file_name = Path(urlparse(url).path).name
    match = re.search(r"QQ[_-]?(\d+(?:\.\d+)+)", file_name, re.IGNORECASE)
    if not match:
        match = re.search(r"(\d+(?:\.\d+)+)", file_name)
    assert match, f"version not found in url: {url}"
    return match.group(1)


def resolve_assets(platform: str) -> tuple[str, list[dict]]:
    info = PLATFORMS[platform]
    config = fetch_config(info["config_url"])
    versions = set()
    assets = []

    config_version = None
    if not info.get("version_from_url"):
        config_version = get_by_path(config, info["version"])
        assert config_version, "version not found"

    update_date = None
    if info.get("update_date"):
        update_date = get_by_path(config, info["update_date"])
        assert update_date, "updateDate not found"

    for asset in info["assets"]:
        raw_url = get_by_path(config, asset["url"])
        assert raw_url, f"download link not found: {asset['url']}"
        if info.get("version_from_url"):
            version = extract_version_from_url(raw_url)
        else:
            version = config_version
            if info.get("match_url_version"):
                url_version = extract_version_from_url(raw_url)
                if url_version != config_version:
                    print(
                        f"skip mismatched link: {raw_url} "
                        f"(version {url_version} != {config_version})"
                    )
                    continue
        versions.add(version)
        assets.append({"raw_url": raw_url, "suffix": asset["suffix"]})

    assert assets, f"no matching assets found for {platform}"
    assert len(versions) == 1, f"mixed versions found: {versions}"
    version = versions.pop()
    if update_date:
        version = f"{version}.{update_date.replace('-', '')}"
    return version, assets


def get_signed_link(url: str) -> str:
    response = request_with_retry(
        "POST",
        SIGN_URL,
        headers=SIGN_HEADERS,
        json={"url": url},
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    assert payload.get("retcode") == 0, f"GetSign failed: {payload}"
    signed_link = payload.get("data", {}).get("url")
    assert signed_link, f"signed link not found: {payload}"
    return signed_link


def get_last_modified(url: str) -> datetime:
    response = request_with_retry("HEAD", url, follow_redirects=True, timeout=30)
    response.raise_for_status()
    time_text = response.headers.get("Last-Modified")
    assert time_text, "Last-Modified header not found"
    return parsedate_to_datetime(time_text).astimezone(timezone.utc)


def release_tag(platform: str, version: str) -> str:
    return f"{platform}-v{version}"


def release_exists(platform: str, version: str) -> bool:
    repo = os.getenv("GITHUB_REPOSITORY", "Vixb1122/qq-versions")
    tag = release_tag(platform, version)
    headers = {}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    response = request_with_retry(
        "GET",
        f"https://api.github.com/repos/{repo}/releases/tags/{tag}",
        headers=headers,
        timeout=30,
    )
    if response.status_code == 404:
        return False
    response.raise_for_status()
    return True


def _download_resumable(url: str, file_path: Path):
    existing_size = file_path.stat().st_size if file_path.exists() else 0
    headers = {}
    if existing_size:
        headers["Range"] = f"bytes={existing_size}-"

    with httpx.stream(
        "GET",
        url,
        headers=headers,
        follow_redirects=True,
        timeout=300,
    ) as response:
        if response.status_code == 416:
            content_range = response.headers.get("Content-Range", "")
            if content_range == f"bytes */{existing_size}":
                return
            file_path.unlink(missing_ok=True)
            raise httpx.RemoteProtocolError("range not satisfiable; restarting download")

        response.raise_for_status()
        mode = "ab" if existing_size and response.status_code == 206 else "wb"
        with open(file_path, mode) as f:
            for chunk in response.iter_bytes():
                f.write(chunk)


def download_and_hash(
    raw_url: str,
    signed_url: str,
    file_path: Path,
) -> tuple[str, str]:
    attempt = 0
    current_url = signed_url

    while True:
        attempt += 1
        try:
            _download_resumable(current_url, file_path)
            break
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            retryable_status = (
                isinstance(exc, httpx.HTTPStatusError)
                and (
                    exc.response.status_code == 403
                    or exc.response.status_code == 429
                    or exc.response.status_code >= 500
                )
            )
            retryable = isinstance(exc, httpx.TransportError) or retryable_status
            if not retryable or attempt >= DOWNLOAD_ATTEMPTS:
                raise
            delay = min(2 ** (attempt - 1), 30)
            print(
                f"download interrupted ({exc}); retrying "
                f"{attempt + 1}/{DOWNLOAD_ATTEMPTS} in {delay}s"
            )
            time.sleep(delay)
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code == 403
            ):
                current_url = get_signed_link(raw_url)

    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest(), current_url


def generate_release_note():
    lines = [
        f"Platform: {PLATFORMS[state['platform']]['name']}",
        f"Version: {state['version']}",
    ]
    for asset in state["assets"]:
        lines.extend(
            [
                "",
                f"File: {asset['file']}",
                f"Download URL: {asset['download_link']}",
                f"SHA256: {asset['SHA256']}",
                f"Last Modified: {asset['last_modified']}",
            ]
        )
    note_path = Path("build/releaseNote.md")
    note_path.parent.mkdir(exist_ok=True)
    note_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_github_output(updated: bool):
    github_output = os.getenv("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as f:
            f.write(f"version={state.get('version', '')}\n")
            f.write(f"updated={str(updated).lower()}\n")


def process_platform(platform: str, write_output: bool = True):
    state["platform"] = platform
    state["version"] = ""
    state["assets"] = []

    version, assets = resolve_assets(platform)
    state["version"] = version
    print(f"{platform}: version {version}")

    if release_exists(platform, version):
        print(f"{platform} version {version} is up to date")
        if write_output:
            write_github_output(False)
        return

    build_dir = Path("build")
    build_dir.mkdir(exist_ok=True)

    for item in assets:
        raw_url = item["raw_url"]
        print(f"official download link: {raw_url}")
        signed_link = get_signed_link(raw_url)
        modified = get_last_modified(signed_link)
        if item["suffix"]:
            file_name = f"QQ_{version}_{item['suffix']}"
        else:
            extension = Path(urlparse(raw_url).path).suffix
            file_name = f"QQ_{version}{extension}"
        install_path = build_dir / file_name

        print(f"downloading {file_name} ...")
        digest, signed_link = download_and_hash(raw_url, signed_link, install_path)
        state["assets"].append(
            {
                "file": file_name,
                "download_link": raw_url,
                "SHA256": digest,
                "last_modified": str(modified),
            }
        )

    generate_release_note()
    print(state)

    if write_output:
        write_github_output(True)


def main():
    parser = argparse.ArgumentParser(description="Archive QQ installers")
    parser.add_argument(
        "platform",
        nargs="?",
        default="all",
        choices=["all", *PLATFORMS],
        help="platform to archive (default: all)",
    )
    args = parser.parse_args()

    if args.platform == "all":
        for platform in PLATFORMS:
            process_platform(platform, write_output=False)
    else:
        process_platform(args.platform)


if __name__ == "__main__":
    main()
