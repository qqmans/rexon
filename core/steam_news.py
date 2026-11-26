from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit, urlunsplit
from dataclasses import dataclass
from datetime import datetime, timezone

from core.i18n import tr
from core.steam_license import READY_OR_NOT_APP_ID

STEAM_NEWS_API = (
    "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
    "?appid={appid}&count={count}"
)
_PREVIEW_LEN = 280
_OFFICIAL_FEED = "steam_community_announcements"
_STEAM_NEWS_HOST_SUFFIXES = (
    "steampowered.com",
    "steamcommunity.com",
    "steamstatic.com",
    "akamaihd.net",
)
_BBCODE_BRACKETS = re.compile(r"\[[^\]]*\]")
_WS = re.compile(r"\s+")
_STEAM_CLAN_TOKEN = "{STEAM_CLAN_IMAGE}"
_STEAM_CLAN_BASE = "https://clan.fastly.steamstatic.com/images"
_IMG_BB = re.compile(r"\[img\]([^\[]+)\[/img\]", re.IGNORECASE)
_IMG_ATTR = re.compile(r'\[img\s+src="([^"]+)"', re.IGNORECASE)
_OG_IMAGE = re.compile(r'property="og:image"\s+content="([^"]+)"', re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class SteamNewsItem:
    title: str
    url: str
    published: datetime
    preview: str
    image_url: str | None = None
    image_data: bytes | None = None


def resolve_steam_clan_image_url(raw: str) -> str | None:
    text = raw.strip()
    if not text:
        return None
    if text.casefold().startswith("http://") or text.casefold().startswith("https://"):
        return text
    if text.startswith(_STEAM_CLAN_TOKEN):
        path = text[len(_STEAM_CLAN_TOKEN) :].lstrip("/")
        if path:
            return f"{_STEAM_CLAN_BASE}/{path}"
    return None


def extract_image_from_contents(contents: str) -> str | None:
    for pattern in (_IMG_BB, _IMG_ATTR):
        for match in pattern.finditer(contents):
            url = resolve_steam_clan_image_url(match.group(1))
            if url:
                return url
    return None


def normalize_http_url(url: str) -> str | None:
    text = url.strip()
    if not text:
        return None
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    path = quote(parts.path, safe="/%")
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def is_official_steam_news_entry(entry: dict) -> bool:
    feedname = str(entry.get("feedname", "")).strip()
    if feedname != _OFFICIAL_FEED:
        return False
    raw_url = str(entry.get("url", "")).strip()
    url = normalize_http_url(raw_url) or raw_url
    parts = urlsplit(url)
    host = parts.netloc.casefold()
    if not host:
        return False
    return any(host == suffix or host.endswith(f".{suffix}") for suffix in _STEAM_NEWS_HOST_SUFFIXES)


def fetch_image_bytes(
    image_url: str,
    *,
    timeout_seconds: float = 15.0,
) -> bytes | None:
    safe_url = normalize_http_url(image_url)
    if not safe_url:
        return None
    request = urllib.request.Request(
        safe_url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) RoN-Launcher/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            data = response.read()
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return None
    except Exception:
        return None
    return data if data else None


def fetch_og_image_url(
    post_url: str,
    *,
    timeout_seconds: float = 12.0,
) -> str | None:
    safe_url = normalize_http_url(post_url)
    if not safe_url:
        return None
    request = urllib.request.Request(
        safe_url,
        headers={"User-Agent": "RoN-Launcher/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            html = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return None
    except Exception:
        return None
    match = _OG_IMAGE.search(html)
    return match.group(1).strip() if match else None


def resolve_news_image_url(entry: dict) -> str | None:
    try:
        contents = str(entry.get("contents", ""))
        from_bbcode = extract_image_from_contents(contents)
        if from_bbcode:
            return from_bbcode
        raw = str(entry.get("url", ""))
        return fetch_og_image_url(raw)
    except Exception:
        return None


def bbcode_to_plain(text: str, *, max_len: int = _PREVIEW_LEN) -> str:
    cleaned = text.replace("\\n", " ").replace("\n", " ")
    cleaned = _BBCODE_BRACKETS.sub(" ", cleaned)
    cleaned = re.sub(r"\s+([.,!?;:])", r"\1", cleaned)
    cleaned = _WS.sub(" ", cleaned).strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def parse_news_items(
    payload: object,
    *,
    official_steam_only: bool = True,
) -> list[SteamNewsItem]:
    if not isinstance(payload, dict):
        raise ValueError(tr("news.parse_not_object"))
    appnews = payload.get("appnews")
    if not isinstance(appnews, dict):
        raise ValueError(tr("news.parse_missing_appnews"))
    raw_items = appnews.get("newsitems")
    if not isinstance(raw_items, list):
        raise ValueError(tr("news.parse_missing_items"))

    items: list[SteamNewsItem] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        if official_steam_only and not is_official_steam_news_entry(entry):
            continue
        title = str(entry.get("title", "")).strip()
        raw_url = str(entry.get("url", "")).strip()
        url = normalize_http_url(raw_url) or raw_url
        if not title or not url:
            continue
        try:
            epoch = int(entry.get("date", 0))
        except (TypeError, ValueError):
            epoch = 0
        published = datetime.fromtimestamp(epoch, tz=timezone.utc).astimezone()
        contents = str(entry.get("contents", ""))
        image_url = resolve_news_image_url(entry)
        image_data = fetch_image_bytes(image_url) if image_url else None
        items.append(
            SteamNewsItem(
                title=title,
                url=url,
                published=published,
                preview=bbcode_to_plain(contents),
                image_url=image_url,
                image_data=image_data,
            )
        )
    return items


def fetch_steam_news(
    app_id: str = READY_OR_NOT_APP_ID,
    *,
    count: int = 10,
    timeout_seconds: float = 20.0,
) -> list[SteamNewsItem]:
    request_count = max(count * 3, count + 20)
    url = STEAM_NEWS_API.format(appid=app_id, count=request_count)
    request = urllib.request.Request(url, headers={"User-Agent": "RoN-Launcher/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise OSError(tr("news.fetch_error", reason=exc.reason)) from exc
    except json.JSONDecodeError as exc:
        raise OSError(tr("news.invalid_json")) from exc
    items = parse_news_items(payload)
    return items[:count]


def format_news_date(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M")