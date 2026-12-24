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

PC_CONFIG_URL = "https://cdn-go.cn/qq-web/im.qq.com_new/latest/rainbow/pcConfig.json"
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
LOG_RESPONSE_HEADERS = (
    "date",
    "age",
    "cache-control",
    "etag",
    "last-modified",
    "vary",
    "server",
    "x-cache-lookup",
    "x-nws-log-uuid",
    "content-type",
    "content-length",
    "content-range",
    "accept-ranges",
    "retry-after",
)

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
}

state = {
    "platform": "",
    "version": "",
    "update_date": "",
    "assets": [],
}


def log(message: str):
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{timestamp}] {message}", flush=True)


def safe_url(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def format_headers(response: httpx.Response, header_names=LOG_RESPONSE_HEADERS) -> str:
    parts = []
    for name in header_names:
        value = response.headers.get(name)
        if value is not None:
            parts.append(f"{name}={value}")
    return " ".join(parts) if parts else "(none)"


def response_body_preview(response: httpx.Response, limit: int = 300) -> str:
    try:
        content = response.read()
    except Exception:
        return ""
    if not content:
        return ""
    return content[:limit].decode("utf-8", errors="replace").replace("\n", " ")


def log_http_error(context: str, response: httpx.Response):
    headers = format_headers(response, tuple(response.headers.keys()))
    body = response_body_preview(response)
    log(
        f"{context}: status={response.status_code} "
        f"url={safe_url(str(response.request.url))} headers=[{headers}] "
        f"body={body!r}"
    )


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
                log(
                    f"{method} {safe_url(url)} returned {response.status_code}; "
                    f"retrying {attempt + 1}/{REQUEST_ATTEMPTS} in {delay}s"
                )
                time.sleep(delay)
                continue
            return response
        except httpx.TransportError as exc:
            if attempt >= REQUEST_ATTEMPTS:
                log(
                    f"{method} {safe_url(url)} failed permanently after "
                    f"{attempt} attempts ({exc!r})"
                )
                raise
            delay = min(2 ** (attempt - 1), 30)
            log(
                f"{method} {safe_url(url)} failed ({exc!r}); retrying "
                f"{attempt + 1}/{REQUEST_ATTEMPTS} in {delay}s"
            )
            time.sleep(delay)
    raise RuntimeError("request retry loop exited unexpectedly")


@lru_cache(maxsize=None)
def fetch_config(config_url: str) -> dict:
    separator = "&" if "?" in config_url else "?"
    request_url = f"{config_url}{separator}_={int(time.time())}"
    log(f"fetch config: {request_url}")
    response = request_with_retry("GET", request_url, timeout=30)
    if response.is_error:
        log_http_error(f"config request failed: {request_url}", response)
    response.raise_for_status()
    log(
        f"config response: url={request_url} status={response.status_code} "
        f"headers=[{format_headers(response)}]"
    )
    try:
        return response.json()
    except Exception:
        log(
            f"config parse failed: url={request_url} "
            f"body={response.text[:500]!r}"
        )
        raise


def extract_version_from_url(url: str) -> str:
    file_name = Path(urlparse(url).path).name
    match = re.search(r"QQ[_-]?(\d+(?:\.\d+)+)", file_name, re.IGNORECASE)
    if not match:
        match = re.search(r"(\d+(?:\.\d+)+)", file_name)
    assert match, f"version not found in url: {url}"
    return match.group(1)


def resolve_assets(platform: str) -> tuple[str, list[dict]]:
    info = PLATFORMS[platform]
    log(f"resolve platform: {platform} ({info['name']})")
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
    state["update_date"] = update_date or ""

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
                    log(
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
        date_part = update_date.replace("-", "")[-6:]
        version = f"{version}.{date_part}"
    log(
        f"resolved config: platform={platform} config_version={config_version} "
        f"update_date={update_date} final_version={version} "
        f"assets={len(assets)}"
    )
    return version, assets


def get_signed_link(url: str) -> str:
    log(f"sign request: {safe_url(url)}")
    response = request_with_retry(
        "POST",
        SIGN_URL,
        headers=SIGN_HEADERS,
        json={"url": url},
        timeout=30,
    )
    if response.is_error:
        log_http_error(f"GetSign request failed: {safe_url(url)}", response)
    response.raise_for_status()
    payload = response.json()
    signed_link = payload.get("data", {}).get("url")
    if payload.get("retcode") != 0 or not signed_link:
        log(
            f"GetSign failed: url={safe_url(url)} "
            f"status={response.status_code} payload={payload}"
        )
    assert payload.get("retcode") == 0, f"GetSign failed: {payload}"
    assert signed_link, f"signed link not found: {payload}"
    log(
        f"sign response: url={safe_url(url)} status={response.status_code} "
        f"retcode={payload.get('retcode')} signed_changed={signed_link != url} "
        f"has_query={bool(urlparse(signed_link).query)}"
    )
    return signed_link


def get_last_modified(url: str) -> datetime:
    response = request_with_retry("HEAD", url, follow_redirects=True, timeout=30)
    if response.is_error:
        log_http_error(f"HEAD failed: {safe_url(url)}", response)
    response.raise_for_status()
    time_text = response.headers.get("Last-Modified")
    log(
        f"HEAD response: url={safe_url(url)} status={response.status_code} "
        f"last_modified={time_text} "
        f"content_length={response.headers.get('Content-Length')} "
        f"accept_ranges={response.headers.get('Accept-Ranges')}"
    )
    assert time_text, "Last-Modified header not found"
    return parsedate_to_datetime(time_text).astimezone(timezone.utc)


def release_tag(platform: str, version: str) -> str:
    return f"{platform}-v{version}"


def github_headers() -> dict[str, str]:
    headers = {}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def release_exists(platform: str, version: str) -> bool:
    repo = os.getenv("GITHUB_REPOSITORY", "Vixb1122/qq-versions")
    tag = release_tag(platform, version)

    log(f"check release: repo={repo} tag={tag}")
    response = request_with_retry(
        "GET",
        f"https://api.github.com/repos/{repo}/releases/tags/{tag}",
        headers=github_headers(),
        timeout=30,
    )
    if response.status_code == 404:
        log(f"release not found: tag={tag}")
        return False
    if response.is_error:
        log_http_error(f"release check failed: tag={tag}", response)
    response.raise_for_status()
    log(f"release exists: tag={tag}")
    return True


def parse_date_part(text: str) -> datetime | None:
    if not re.fullmatch(r"\d{6}", text):
        return None
    try:
        return datetime.strptime(text, "%y%m%d")
    except ValueError:
        return None


def has_newer_release_date(platform: str, update_date: str) -> bool:
    repo = os.getenv("GITHUB_REPOSITORY", "Vixb1122/qq-versions")
    config_date = parse_date_part(update_date.replace("-", "")[-6:])
    assert config_date, f"invalid updateDate: {update_date}"
    prefix = f"{platform}-v"
    headers = github_headers()
    page = 1
    while True:
        log(f"list releases: repo={repo} platform={platform} page={page}")
        response = request_with_retry(
            "GET",
            f"https://api.github.com/repos/{repo}/releases",
            headers=headers,
            params={"per_page": 100, "page": page},
            timeout=30,
        )
        if response.is_error:
            log_http_error(f"list releases failed: repo={repo} page={page}", response)
        response.raise_for_status()
        batch = response.json()
        for release in batch:
            if release.get("draft"):
                continue
            tag = release.get("tag_name", "")
            if not tag.startswith(prefix):
                continue
            tag_date = parse_date_part(tag.rsplit(".", 1)[-1])
            if tag_date and tag_date > config_date:
                log(
                    f"skip stale config: platform={platform} "
                    f"config_date={update_date} newer_tag={tag}"
                )
                return True
        if len(batch) < 100:
            return False
        page += 1


def _download_resumable(url: str, file_path: Path):
    existing_size = file_path.stat().st_size if file_path.exists() else 0
    headers = {}
    if existing_size:
        headers["Range"] = f"bytes={existing_size}-"
        log(f"resume download: file={file_path.name} offset={existing_size}B")

    with httpx.stream(
        "GET",
        url,
        headers=headers,
        follow_redirects=True,
        timeout=300,
    ) as response:
        if response.status_code == 416:
            content_range = response.headers.get("Content-Range", "")
            log(
                f"download range not satisfiable: file={file_path.name} "
                f"offset={existing_size}B content_range={content_range}"
            )
            if content_range == f"bytes */{existing_size}":
                log(f"download already complete: file={file_path.name}")
                return
            file_path.unlink(missing_ok=True)
            log(f"restarting download from byte 0: file={file_path.name}")
            raise httpx.RemoteProtocolError("range not satisfiable; restarting download")

        if response.status_code >= 400:
            log_http_error(f"download failed: file={file_path.name}", response)
        response.raise_for_status()
        mode = "ab" if existing_size and response.status_code == 206 else "wb"
        log(
            f"download response: file={file_path.name} "
            f"status={response.status_code} "
            f"content_length={response.headers.get('Content-Length')} "
            f"content_range={response.headers.get('Content-Range')} "
            f"write_mode={mode}"
        )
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
    started_at = time.monotonic()

    while True:
        attempt += 1
        try:
            current_size = file_path.stat().st_size if file_path.exists() else 0
            log(
                f"download attempt: file={file_path.name} "
                f"attempt={attempt}/{DOWNLOAD_ATTEMPTS} offset={current_size}B"
            )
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
            current_size = file_path.stat().st_size if file_path.exists() else 0
            if not retryable or attempt >= DOWNLOAD_ATTEMPTS:
                log(
                    f"download failed permanently: file={file_path.name} "
                    f"attempt={attempt}/{DOWNLOAD_ATTEMPTS} "
                    f"downloaded={current_size}B error={exc!r}"
                )
                if isinstance(exc, httpx.HTTPStatusError):
                    log_http_error(
                        f"download HTTP failure: file={file_path.name}",
                        exc.response,
                    )
                raise
            delay = min(2 ** (attempt - 1), 30)
            log(
                f"download interrupted: file={file_path.name} "
                f"attempt={attempt}/{DOWNLOAD_ATTEMPTS} "
                f"downloaded={current_size}B error={exc!r}; "
                f"retrying in {delay}s"
            )
            time.sleep(delay)
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code == 403
            ):
                log(f"refreshing signed link: {safe_url(raw_url)}")
                current_url = get_signed_link(raw_url)

    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hasher.update(chunk)
    elapsed = time.monotonic() - started_at
    log(
        f"download complete: file={file_path.name} "
        f"size={file_path.stat().st_size}B elapsed={elapsed:.2f}s"
    )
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
        log(
            f"write GITHUB_OUTPUT: version={state.get('version', '')} "
            f"updated={str(updated).lower()}"
        )
        with open(github_output, "a", encoding="utf-8") as f:
            f.write(f"version={state.get('version', '')}\n")
            f.write(f"updated={str(updated).lower()}\n")


def process_platform(platform: str, write_output: bool = True):
    state["platform"] = platform
    state["version"] = ""
    state["assets"] = []

    log(f"platform start: {platform} ({PLATFORMS[platform]['name']})")
    version, assets = resolve_assets(platform)
    state["version"] = version
    log(f"{platform}: version {version}")

    if release_exists(platform, version):
        log(f"{platform} version {version} is up to date")
        if write_output:
            write_github_output(False)
        return

    if has_newer_release_date(platform, state["update_date"]):
        if write_output:
            write_github_output(False)
        return

    build_dir = Path("build")
    build_dir.mkdir(exist_ok=True)

    for index, item in enumerate(assets, start=1):
        raw_url = item["raw_url"]
        log(f"[{index}/{len(assets)}] asset start: raw_url={raw_url}")
        signed_link = get_signed_link(raw_url)
        modified = get_last_modified(signed_link)
        if item["suffix"]:
            file_name = f"QQ_{version}_{item['suffix']}"
        else:
            extension = Path(urlparse(raw_url).path).suffix
            file_name = f"QQ_{version}{extension}"
        install_path = build_dir / file_name

        log(f"[{index}/{len(assets)}] downloading {file_name} ...")
        digest, signed_link = download_and_hash(raw_url, signed_link, install_path)
        state["assets"].append(
            {
                "file": file_name,
                "download_link": raw_url,
                "SHA256": digest,
                "last_modified": str(modified),
            }
        )
        log(
            f"[{index}/{len(assets)}] asset complete: file={file_name} "
            f"size={install_path.stat().st_size}B sha256={digest} "
            f"last_modified={modified} download_url={raw_url}"
        )

    generate_release_note()
    log("release note written: build/releaseNote.md")
    log(f"platform complete: platform={platform} state={state}")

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
