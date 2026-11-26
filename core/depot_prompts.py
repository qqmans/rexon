from __future__ import annotations

import re

STEAM_MOBILE_CONFIRM_PATTERN = re.compile(
    r"mobile\s+app.*confirm|confirm.*sign\s+in.*mobile|use the steam mobile app",
    re.I,
)

STEAM_GUARD_CODE_PATTERNS = (
    re.compile(r"enter.*2[- ]?factor", re.I),
    re.compile(r"enter.*auth.*code", re.I),
    re.compile(r"enter your 2 factor", re.I),
    re.compile(r"2-factor auth code", re.I),
    re.compile(r"auth code sent to", re.I),
)

PASSWORD_PROMPT_PATTERNS = (
    re.compile(r"password\s*:", re.I),
    re.compile(r"enter.*password", re.I),
)


def buffer_may_contain_depot_prompt(text: str) -> bool:
    if STEAM_MOBILE_CONFIRM_PATTERN.search(text):
        return True
    if any(pattern.search(text) for pattern in STEAM_GUARD_CODE_PATTERNS):
        return True
    if any(pattern.search(text) for pattern in PASSWORD_PROMPT_PATTERNS):
        return True
    return False


def line_indicates_steam_auth_wait(line: str) -> bool:
    if STEAM_MOBILE_CONFIRM_PATTERN.search(line):
        return True
    return any(pattern.search(line) for pattern in STEAM_GUARD_CODE_PATTERNS)