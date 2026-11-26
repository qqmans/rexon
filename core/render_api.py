from __future__ import annotations

from typing import Literal

RenderApi = Literal["dx11", "dx12"]

DEFAULT_RENDER_API: RenderApi = "dx12"

RENDER_API_CHOICES: tuple[tuple[str, RenderApi], ...] = (
    ("DirectX 12", "dx12"),
    ("DirectX 11", "dx11"),
)


def render_launch_flag(api: str) -> str:
    if api == "dx11":
        return "-dx11"
    return "-dx12"


def normalize_render_api(value: str | None) -> RenderApi:
    if value == "dx11":
        return "dx11"
    return "dx12"