from __future__ import annotations

from typing import Tuple


OFFSET_FACTORS: Tuple[float, ...] = tuple(
    0.05 + (0.15 - 0.05) * index / 9 for index in range(10)
)


def offset_group_name(offset_factor: float) -> str:
    return f"offset_{offset_factor * 100:05.2f}pct".replace(".", "_")


OFFSET_GROUPS: Tuple[Tuple[str, float], ...] = tuple(
    (offset_group_name(factor), factor) for factor in OFFSET_FACTORS
)
