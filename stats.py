import json
import os
from datetime import datetime, timezone
from pathlib import Path

from main import PLATFORMS, log, log_http_error, request_with_retry

PER_PAGE = 100


def fetch_releases(repo: str, token: str | None) -> list[dict]:
    headers = {
        "accept": "application/vnd.github+json",
        "x-github-api-version": "2022-11-28",
    }
    if token:
        headers["authorization"] = f"Bearer {token}"

    releases = []
    page = 1
    while True:
        log(f"fetch releases: repo={repo} page={page}")
        response = request_with_retry(
            "GET",
            f"https://api.github.com/repos/{repo}/releases",
            headers=headers,
            params={"per_page": PER_PAGE, "page": page},
            timeout=30,
        )
        if response.is_error:
            log_http_error(f"fetch releases failed: repo={repo} page={page}", response)
        response.raise_for_status()
        batch = response.json()
        releases.extend(batch)
        if len(batch) < PER_PAGE:
            return releases
        page += 1


def compute_stats(releases: list[dict]) -> dict:
    stats = {
        platform.replace("-", "_"): {"latest": 0, "total": 0}
        for platform in PLATFORMS
    }
    latest_versions = {}
    platforms = sorted(PLATFORMS, key=len, reverse=True)

    for release in releases:
        if release.get("draft"):
            continue
        tag = release.get("tag_name", "")
        platform = next(
            (key for key in platforms if tag.startswith(f"{key}-v")),
            None,
        )
        if platform is None:
            log(f"skip unknown release tag: {tag}")
            continue
        version_text = tag[len(f"{platform}-v"):]
        try:
            version_key = tuple(int(part) for part in version_text.split("."))
        except ValueError:
            log(f"skip unparseable release tag: {tag}")
            continue

        downloads = sum(
            int(asset.get("download_count", 0))
            for asset in release.get("assets", [])
        )
        stat_key = platform.replace("-", "_")
        stats[stat_key]["total"] += downloads
        if version_key > latest_versions.get(platform, ()):
            latest_versions[platform] = version_key
            stats[stat_key]["latest"] = downloads
        log(
            f"release tag={tag} downloads={downloads} "
            f"released_at={release.get('published_at') or release.get('created_at')}"
        )

    stats["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return stats


def main():
    repo = os.getenv("GITHUB_REPOSITORY", "Vixb1122/qq-versions")
    token = os.getenv("GITHUB_TOKEN")
    releases = fetch_releases(repo, token)
    stats = compute_stats(releases)
    stats_path = Path("stats.json")
    stats_path.write_text(
        json.dumps(stats, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    log(f"stats written: path={stats_path} stats={stats}")


if __name__ == "__main__":
    main()
