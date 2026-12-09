"""Паузы между запросами к ГРЛС, чтобы не выглядеть ботом."""

from __future__ import annotations

import random
import time

from app_log import say
from settings import (
    GRLS_GROUP_PAUSE_MAX,
    GRLS_GROUP_PAUSE_MIN,
    GRLS_GROUP_SIZE,
    GRLS_PAUSE_MAX,
    GRLS_PAUSE_MIN,
)


def wait(minimum: float, maximum: float, reason: str) -> None:
    """Выдерживает случайную паузу в заданном диапазоне.

    Args:
        minimum: Минимальная пауза в секундах.
        maximum: Максимальная пауза в секундах.
        reason: Пояснение для лога, например "между препаратами".
    """
    delay = random.uniform(minimum, maximum)
    say(f"[грлс] пауза {delay:.1f} с ({reason})")
    time.sleep(delay)


def pause_before_next(searched: int) -> None:
    """Пауза перед следующим препаратом, а каждые N препаратов — длинная.

    Args:
        searched: Сколько поисков уже выполнено.
    """
    if searched % GRLS_GROUP_SIZE == 0:
        say(f"[грлс] группа из {GRLS_GROUP_SIZE} препаратов завершена")
        wait(GRLS_GROUP_PAUSE_MIN, GRLS_GROUP_PAUSE_MAX, "между группами")
        return
    wait(GRLS_PAUSE_MIN, GRLS_PAUSE_MAX, "между препаратами")


# Время последнего одиночного вызова сервера (монотонное, в секундах)
_last_call = 0.0


def throttle(minimum: float = GRLS_PAUSE_MIN) -> None:
    """Держит минимальный интервал между одиночными запросами к ГРЛС.

    Нужна, когда препараты запрашивают по одному через MCP-сервер: внешнего
    цикла с паузами там нет, а серия вызовов подряд приводит к ответу 503.

    Args:
        minimum: Минимальный интервал между запросами в секундах.
    """
    global _last_call
    now = time.monotonic()
    if _last_call:
        gap = now - _last_call
        if gap < minimum:
            wait(minimum - gap, minimum - gap + 1.0, "перед одиночным запросом")
    _last_call = time.monotonic()
