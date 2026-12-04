from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Literal

from core.version_info import APP_VERSION

_RELEASES_URL = "https://api.github.com/repos/qqmans/rexon/releases/latest"


@dataclass(frozen=True, slots=True)
class UpdateCheckResult:
    status: Literal["available", "current", "error"]
    tag_name: str = ""
    html_url: str = ""


def _parse_version(tag: str) -> tuple[int, ...] | None:
    text = tag.strip()
    if text.lower().startswith("v"):
        text = text[1:]
    if not text:
        return None
    parts: list[int] = []
    for piece in text.split("."):
        if not piece.isdigit():
            return None
        parts.append(int(piece))
    return tuple(parts) if parts else None


def is_newer(latest_tag: str, current: str) -> bool:
    latest = _parse_version(latest_tag)
    now = _parse_version(current)
    if latest is None or now is None:
        return False
    width = max(len(latest), len(now))
    latest_pad = latest + (0,) * (width - len(latest))
    now_pad = now + (0,) * (width - len(now))
    return latest_pad > now_pad


def fetch_latest_release(timeout: float = 5) -> tuple[str, str] | None:
    try:
        request = urllib.request.Request(
            _RELEASES_URL,
            headers={
                "User-Agent": "Rexon-Launcher",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            return None
        tag = payload.get("tag_name")
        url = payload.get("html_url")
        if not isinstance(tag, str) or not isinstance(url, str):
            return None
        if not tag.strip() or not url.strip():
            return None
        return tag.strip(), url.strip()
    except (
        urllib.error.URLError,
        urllib.error.HTTPError,
        TimeoutError,
        OSError,
        ValueError,
        json.JSONDecodeError,
    ):
        return None


def check_for_update(current: str | None = None) -> UpdateCheckResult:
    version = (current or APP_VERSION).strip()
    latest = fetch_latest_release()
    if latest is None:
        return UpdateCheckResult("error")
    tag, url = latest
    if is_newer(tag, version):
        return UpdateCheckResult("available", tag_name=tag, html_url=url)
    return UpdateCheckResult("current", tag_name=tag, html_url=url)