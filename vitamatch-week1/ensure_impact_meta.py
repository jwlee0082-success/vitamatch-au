#!/usr/bin/env python3
"""Patch Streamlit's packaged static/index.html with Impact verification meta.

Dynamically resolves:
  <streamlit_package>/static/index.html

Inserts exactly once inside <head>:
  <meta name='impact-site-verification' value='3997665e-44c6-4071-9961-e0a684f74a3c'>

Prints verification logs suitable for Docker build and container startup.
Exit codes (CLI):
  0 = meta present and verified
  1 = could not locate / patch / verify index.html
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

IMPACT_META_NAME = "impact-site-verification"
IMPACT_META_VALUE = "3997665e-44c6-4071-9961-e0a684f74a3c"
IMPACT_META_TAG = (
    f"<meta name='{IMPACT_META_NAME}' value='{IMPACT_META_VALUE}'>"
)


def find_streamlit_index_html() -> Path | None:
    """Resolve Streamlit's packaged static/index.html dynamically."""
    try:
        import streamlit
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL: cannot import streamlit ({exc})", flush=True)
        return None

    package_root = Path(streamlit.__file__).resolve().parent
    candidates = [
        package_root / "static" / "index.html",
        package_root / "static" / "index.htm",
    ]
    for path in candidates:
        print(f"[impact-meta] probe: {path}", flush=True)
        if path.is_file():
            print(f"[impact-meta] found: {path}", flush=True)
            return path

    print(
        f"[impact-meta] FAIL: index.html not found under {package_root}",
        flush=True,
    )
    return None


def _meta_present(html: str) -> bool:
    if IMPACT_META_NAME not in html:
        return False
    # Accept either single or double quotes around name/value.
    pattern = (
        r"<meta\s+[^>]*name\s*=\s*['\"]"
        + re.escape(IMPACT_META_NAME)
        + r"['\"][^>]*>"
    )
    return re.search(pattern, html, flags=re.IGNORECASE) is not None


def ensure_impact_meta(*, strict: bool = False) -> bool:
    """Insert Impact meta into Streamlit index.html <head> and verify.

    Returns True when the served index.html contains the verification meta.
    When ``strict`` is True, missing files / write failures raise SystemExit(1)
    for Docker / startup scripts.
    """
    index = find_streamlit_index_html()
    if index is None:
        if strict:
            raise SystemExit(1)
        return False

    try:
        html = index.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL: cannot read {index} ({exc})", flush=True)
        if strict:
            raise SystemExit(1)
        return False

    if _meta_present(html):
        print(
            f"[impact-meta] OK: already present in {index} "
            f"(value={IMPACT_META_VALUE})",
            flush=True,
        )
        return True

    if "</head>" not in html.lower():
        print(f"[impact-meta] FAIL: no </head> in {index}", flush=True)
        if strict:
            raise SystemExit(1)
        return False

    # Preserve original </head> casing when replacing.
    match = re.search(r"</head>", html, flags=re.IGNORECASE)
    assert match is not None
    close = match.group(0)
    updated = (
        html[: match.start()]
        + f"    {IMPACT_META_TAG}\n{close}"
        + html[match.end() :]
    )

    try:
        index.write_text(updated, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL: cannot write {index} ({exc})", flush=True)
        if strict:
            raise SystemExit(1)
        return False

    verified = index.read_text(encoding="utf-8")
    if not _meta_present(verified):
        print(
            f"[impact-meta] FAIL: write succeeded but meta missing in {index}",
            flush=True,
        )
        if strict:
            raise SystemExit(1)
        return False

    print(
        f"[impact-meta] OK: inserted into {index} "
        f"(tag={IMPACT_META_TAG})",
        flush=True,
    )
    return True


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    strict = "--strict" in args or "-s" in args
    ok = ensure_impact_meta(strict=strict)
    if ok:
        print("[impact-meta] VERIFY PASS", flush=True)
        return 0
    print("[impact-meta] VERIFY FAIL", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
