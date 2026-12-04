from __future__ import annotations

import json
from io import BytesIO
from unittest.mock import patch

from core.update_check import fetch_latest_release, is_newer


def test_is_newer_versions() -> None:
    assert is_newer("v1.2.0", "1.1.9")
    assert is_newer("1.2.0", "1.1.9")
    assert not is_newer("1.1.0", "1.1.0")
    assert not is_newer("1.0.0", "1.1.0")
    assert not is_newer("not-a-version", "1.0.0")
    assert not is_newer("1.0", "1.0.0")


def test_fetch_latest_release_parses_response() -> None:
    payload = json.dumps(
        {"tag_name": "v1.2.0", "html_url": "https://github.com/qqmans/rexon/releases/tag/v1.2.0"}
    ).encode("utf-8")

    class _Response:
        def read(self) -> bytes:
            return payload

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    with patch("core.update_check.urllib.request.urlopen", return_value=_Response()):
        got = fetch_latest_release()

    assert got == ("v1.2.0", "https://github.com/qqmans/rexon/releases/tag/v1.2.0")


def test_fetch_latest_release_returns_none_on_error() -> None:
    with patch("core.update_check.urllib.request.urlopen", side_effect=OSError("offline")):
        assert fetch_latest_release() is None

    bad = BytesIO(b"{not json")
    class _BadResponse:
        def read(self) -> bytes:
            return bad.read()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    with patch("core.update_check.urllib.request.urlopen", return_value=_BadResponse()):
        assert fetch_latest_release() is None