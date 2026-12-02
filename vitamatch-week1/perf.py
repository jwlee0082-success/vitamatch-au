#!/usr/bin/env python3
"""Lightweight stage timing for mobile UX bottlenecks.

Logs go to stdout (Railway) as:
  [perf] stage=initial_load ms=42.5 ok=1 detail=...
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Iterator

logger = logging.getLogger("vitamatch.perf")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def perf_log(stage: str, ms: float, *, ok: bool = True, detail: str = "") -> None:
    flag = "1" if ok else "0"
    extra = f" detail={detail}" if detail else ""
    logger.info("[perf] stage=%s ms=%.1f ok=%s%s", stage, ms, flag, extra)


@contextmanager
def timed(stage: str, *, detail: str = "") -> Iterator[dict[str, object]]:
    """Context manager that always logs elapsed ms for a stage."""
    bag: dict[str, object] = {"ok": True, "detail": detail}
    t0 = time.perf_counter()
    try:
        yield bag
    except Exception:
        bag["ok"] = False
        raise
    finally:
        ms = (time.perf_counter() - t0) * 1000.0
        perf_log(
            stage,
            ms,
            ok=bool(bag.get("ok", True)),
            detail=str(bag.get("detail") or detail or ""),
        )
