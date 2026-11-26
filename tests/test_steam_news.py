from datetime import datetime, timezone
from unittest.mock import patch

from core.steam_news import (
    bbcode_to_plain,
    extract_image_from_contents,
    format_news_date,
    is_official_steam_news_entry,
    normalize_http_url,
    parse_news_items,
    resolve_steam_clan_image_url,
)


def test_bbcode_to_plain() -> None:
    text = "[h1]Title[/h1][p]Hello [b]world[/b].[/p]"
    assert bbcode_to_plain(text) == "Title Hello world."
    long = "a" * 400
    assert bbcode_to_plain(long, max_len=50).endswith("…")
    assert len(bbcode_to_plain(long, max_len=50)) == 50


def test_normalize_http_url_spaces() -> None:
    raw = (
        "https://steamstore-a.akamaihd.net/news/externalpost/"
        "PlayGround.ru - официальная группа/1845383656376661"
    )
    normalized = normalize_http_url(raw)
    assert normalized is not None
    assert " " not in normalized
    assert "%20" in normalized or "%D0" in normalized


def test_steam_clan_image_url() -> None:
    raw = "{STEAM_CLAN_IMAGE}/36750080/abc.jpg"
    assert resolve_steam_clan_image_url(raw) == (
        "https://clan.fastly.steamstatic.com/images/36750080/abc.jpg"
    )
    assert extract_image_from_contents(f"[img]{raw}[/img]") == (
        "https://clan.fastly.steamstatic.com/images/36750080/abc.jpg"
    )


def test_official_steam_news_entry() -> None:
    assert is_official_steam_news_entry(
        {
            "feedname": "steam_community_announcements",
            "url": "https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1",
        }
    )
    assert not is_official_steam_news_entry(
        {
            "feedname": "SteamDB",
            "url": "https://steamstore-a.akamaihd.net/news/externalpost/SteamDB/1",
        }
    )


def test_parse_news_items() -> None:
    payload = {
        "appnews": {
            "newsitems": [
                {
                    "title": "Patch Notes",
                    "feedname": "steam_community_announcements",
                    "url": "https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1",
                    "date": 1700000000,
                    "contents": "[p]Short body.[/p]",
                },
            ],
        },
    }
    with (
        patch("core.steam_news.fetch_og_image_url", return_value=None),
        patch("core.steam_news.fetch_image_bytes", return_value=None),
    ):
        items = parse_news_items(payload)
    assert len(items) == 1
    assert items[0].title == "Patch Notes"
    assert "steam_community_announcements" in items[0].url
    assert items[0].preview == "Short body."
    assert items[0].published == datetime.fromtimestamp(1700000000, tz=timezone.utc)


def test_format_news_date() -> None:
    moment = datetime(2024, 5, 1, 12, 30, tzinfo=timezone.utc)
    assert format_news_date(moment) == "2024-05-01 12:30"