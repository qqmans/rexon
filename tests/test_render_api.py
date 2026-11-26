from __future__ import annotations

from core.render_api import normalize_render_api, render_launch_flag


def test_render_flags() -> None:
    assert render_launch_flag("dx11") == "-dx11"
    assert render_launch_flag("dx12") == "-dx12"
    assert normalize_render_api("dx11") == "dx11"
    assert normalize_render_api("unknown") == "dx12"