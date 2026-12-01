#!/usr/bin/env python3
"""Patch every Streamlit packaged index.html with Impact verification meta.

Searches:
  - <streamlit_package>/static/index.html
  - site-packages/**/streamlit/**/static/**/index.html
  - sys.path / importlib roots for any static/index.html under streamlit

Inserts exactly once inside <head>:
  <meta name='impact-site-verification' value='3997665e-44c6-4071-9961-e0a684f74a3c'>

Prints verification logs (path + whether the exact string is in the file).
Exit codes (CLI):
  0 = at least one index.html verified with the meta string
  1 = could not locate / patch / verify
"""

from __future__ import annotations

import re
import site
import sys
from pathlib import Path

IMPACT_META_NAME = "impact-site-verification"
IMPACT_META_VALUE = "3997665e-44c6-4071-9961-e0a684f74a3c"
IMPACT_META_TAG = (
    f"<meta name='{IMPACT_META_NAME}' value='{IMPACT_META_VALUE}'>"
)

# Markers that identify Streamlit's shell HTML (avoid random index.html hits).
_STREAMLIT_INDEX_MARKERS = (
    "streamlit",
    "stApp",
    "root",
)


def _looks_like_streamlit_index(path: Path) -> bool:
    try:
        sample = path.read_text(encoding="utf-8", errors="ignore")[:8000].lower()
    except Exception:  # noqa: BLE001
        return False
    if "<head" not in sample or "</head>" not in sample:
        return False
    return any(marker.lower() in sample for marker in _STREAMLIT_INDEX_MARKERS) or (
        "streamlit" in str(path).lower()
    )


def _unique_existing(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for raw in paths:
        try:
            path = raw.resolve()
        except Exception:  # noqa: BLE001
            path = raw
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        if path.is_file():
            out.append(path)
    return out


def _site_package_roots() -> list[Path]:
    roots: list[Path] = []
    for entry in list(site.getsitepackages()) + [site.getusersitepackages()]:
        if entry:
            roots.append(Path(entry))
    for entry in sys.path:
        if not entry:
            continue
        p = Path(entry)
        name = p.name.lower()
        if name in {"site-packages", "dist-packages"} or "site-packages" in str(p):
            roots.append(p)
    # Also walk parents of the imported streamlit module when available.
    try:
        import streamlit

        roots.append(Path(streamlit.__file__).resolve().parent)
        roots.append(Path(streamlit.__file__).resolve().parents[1])
    except Exception:  # noqa: BLE001
        pass
    return _unique_existing_dirs(roots)


def _unique_existing_dirs(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for raw in paths:
        try:
            path = raw.resolve()
        except Exception:  # noqa: BLE001
            path = raw
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        if path.is_dir():
            out.append(path)
    return out


def find_streamlit_index_html_paths() -> list[Path]:
    """Find all Streamlit static index.html candidates under site-packages/static."""
    candidates: list[Path] = []

    # 1) Canonical import path.
    try:
        import streamlit

        package_root = Path(streamlit.__file__).resolve().parent
        candidates.extend(
            [
                package_root / "static" / "index.html",
                package_root / "static" / "index.htm",
            ]
        )
        print(f"[impact-meta] streamlit package root: {package_root}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] WARN: cannot import streamlit ({exc})", flush=True)

    # 2) Broad search: site-packages + sys.path roots for streamlit/**/static/index.html
    for root in _site_package_roots():
        print(f"[impact-meta] scan root: {root}", flush=True)
        # Prefer explicit streamlit package layouts first.
        for pattern in (
            "streamlit/static/index.html",
            "streamlit/**/static/index.html",
            "**/streamlit/static/index.html",
            "**/streamlit/**/static/**/index.html",
            "**/static/index.html",
        ):
            try:
                matches = list(root.glob(pattern))
            except Exception:  # noqa: BLE001
                matches = []
            for match in matches:
                # Keep searches bounded to streamlit-ish paths when using broad static glob.
                if pattern == "**/static/index.html" and "streamlit" not in str(match).lower():
                    continue
                candidates.append(match)

    existing = _unique_existing(candidates)
    verified: list[Path] = []
    for path in existing:
        print(f"[impact-meta] probe: {path}", flush=True)
        if _looks_like_streamlit_index(path):
            print(f"[impact-meta] found streamlit index: {path}", flush=True)
            verified.append(path)
        else:
            print(f"[impact-meta] skip (not streamlit shell): {path}", flush=True)

    if not verified:
        print("[impact-meta] FAIL: no Streamlit index.html found in site-packages/static", flush=True)
    return verified


def find_streamlit_index_html() -> Path | None:
    """Backward-compatible helper: primary (first) Streamlit index.html."""
    paths = find_streamlit_index_html_paths()
    return paths[0] if paths else None


def _meta_present(html: str) -> bool:
    if IMPACT_META_TAG in html:
        return True
    if IMPACT_META_NAME not in html or IMPACT_META_VALUE not in html:
        return False
    pattern = (
        r"<meta\s+[^>]*name\s*=\s*['\"]"
        + re.escape(IMPACT_META_NAME)
        + r"['\"][^>]*value\s*=\s*['\"]"
        + re.escape(IMPACT_META_VALUE)
        + r"['\"][^>]*>"
    )
    return re.search(pattern, html, flags=re.IGNORECASE) is not None


def _insert_meta_in_head(html: str) -> str | None:
    if _meta_present(html):
        return html
    match = re.search(r"</head>", html, flags=re.IGNORECASE)
    if match is None:
        return None
    close = match.group(0)
    return (
        html[: match.start()]
        + f"    {IMPACT_META_TAG}\n{close}"
        + html[match.end() :]
    )


def _verify_file_contains_meta(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] VERIFY FAIL: cannot re-read {path} ({exc})", flush=True)
        return False
    ok = IMPACT_META_TAG in text or _meta_present(text)
    if ok:
        # Show the exact matching line for Railway logs.
        line = next(
            (ln.strip() for ln in text.splitlines() if IMPACT_META_NAME in ln),
            IMPACT_META_TAG,
        )
        print(
            f"[impact-meta] VERIFY OK: string present in {path}",
            flush=True,
        )
        print(f"[impact-meta] VERIFY LINE: {line}", flush=True)
        return True
    print(
        f"[impact-meta] VERIFY FAIL: expected tag missing in {path}",
        flush=True,
    )
    print(f"[impact-meta] EXPECTED: {IMPACT_META_TAG}", flush=True)
    return False


def ensure_impact_meta(*, strict: bool = False) -> bool:
    """Insert Impact meta into every Streamlit index.html <head> and verify."""
    paths = find_streamlit_index_html_paths()
    if not paths:
        if strict:
            raise SystemExit(1)
        return False

    any_ok = False
    for index in paths:
        try:
            html = index.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            print(f"[impact-meta] FAIL: cannot read {index} ({exc})", flush=True)
            continue

        if _meta_present(html):
            print(
                f"[impact-meta] OK: already present in {index}",
                flush=True,
            )
            if _verify_file_contains_meta(index):
                any_ok = True
            continue

        updated = _insert_meta_in_head(html)
        if updated is None:
            print(f"[impact-meta] FAIL: no </head> in {index}", flush=True)
            continue

        try:
            index.write_text(updated, encoding="utf-8")
            print(f"[impact-meta] OK: inserted into {index}", flush=True)
            print(f"[impact-meta] INSERTED TAG: {IMPACT_META_TAG}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[impact-meta] FAIL: cannot write {index} ({exc})", flush=True)
            continue

        if _verify_file_contains_meta(index):
            any_ok = True

    if any_ok:
        print("[impact-meta] VERIFY PASS (at least one Streamlit index.html)", flush=True)
        return True

    print("[impact-meta] VERIFY FAIL (no index.html contains Impact meta)", flush=True)
    if strict:
        raise SystemExit(1)
    return False


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    strict = "--strict" in args or "-s" in args
    ok = ensure_impact_meta(strict=strict)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
