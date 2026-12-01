#!/usr/bin/env python3
"""Locate the Streamlit-served index.html, patch Impact meta into <head>, verify.

Railway / Docker containers must put this exact tag in the HTML shell browsers
download for https://vitamatch.com.au:

  <meta name='impact-site-verification' value='3997665e-44c6-4071-9961-e0a684f74a3c'>

Steps:
  1. Resolve the path Streamlit actually serves via file_util.get_static_dir().
  2. Search the container for other index.html copies (site-packages/static/app).
  3. Insert the meta into <head> when missing.
  4. Re-read the file and log whether the exact string is present.
"""

from __future__ import annotations

import os
import re
import site
import sys
from pathlib import Path

IMPACT_META_NAME = "impact-site-verification"
IMPACT_META_VALUE = "3997665e-44c6-4071-9961-e0a684f74a3c"
IMPACT_META_TAG = (
    f"<meta name='{IMPACT_META_NAME}' value='{IMPACT_META_VALUE}'>"
)

_STREAMLIT_INDEX_MARKERS = ("streamlit", "stapp", "data-testid", "root")


def served_streamlit_index_html() -> Path | None:
    """Return the index.html path Streamlit's web server serves to browsers."""
    try:
        from streamlit.file_util import get_static_dir

        static_dir = Path(get_static_dir()).resolve()
        index = static_dir / "index.html"
        print(
            f"[impact-meta] Streamlit get_static_dir() => {static_dir}",
            flush=True,
        )
        if index.is_file():
            print(
                f"[impact-meta] SERVED index.html (browser shell) => {index}",
                flush=True,
            )
            return index
        print(
            f"[impact-meta] WARN: get_static_dir index missing: {index}",
            flush=True,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] WARN: get_static_dir failed ({exc})", flush=True)

    # Fallback: imported streamlit package static folder.
    try:
        import streamlit

        index = Path(streamlit.__file__).resolve().parent / "static" / "index.html"
        print(f"[impact-meta] fallback package index => {index}", flush=True)
        if index.is_file():
            print(
                f"[impact-meta] SERVED index.html (fallback) => {index}",
                flush=True,
            )
            return index
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] WARN: streamlit import failed ({exc})", flush=True)
    return None


def _unique_files(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for raw in paths:
        try:
            path = raw.resolve()
        except Exception:  # noqa: BLE001
            path = raw
        key = str(path)
        if key in seen or not path.is_file():
            continue
        seen.add(key)
        out.append(path)
    return out


def _scan_roots() -> list[Path]:
    roots: list[Path] = []
    for entry in (
        list(site.getsitepackages())
        + [site.getusersitepackages()]
        + list(sys.path)
        + [
            os.environ.get("VIRTUAL_ENV", ""),
            "/app",
            "/usr/local/lib",
            "/usr/lib",
            str(Path.cwd()),
            str(Path(__file__).resolve().parent),
        ]
    ):
        if not entry:
            continue
        p = Path(entry)
        try:
            p = p.resolve()
        except Exception:  # noqa: BLE001
            pass
        if p.is_dir():
            roots.append(p)
        # If sys.path points at a .py file's parent already handled; if venv root,
        # also consider lib/python*/site-packages.
        if p.is_dir():
            for child in p.glob("lib/python*/site-packages"):
                if child.is_dir():
                    roots.append(child)
    # De-dupe dirs
    seen: set[str] = set()
    out: list[Path] = []
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        seen.add(key)
        out.append(root)
    return out


def _looks_like_streamlit_shell(path: Path) -> bool:
    try:
        sample = path.read_text(encoding="utf-8", errors="ignore")[:12000].lower()
    except Exception:  # noqa: BLE001
        return False
    if "<head" not in sample or "</head>" not in sample:
        return False
    if "streamlit" in str(path).lower():
        return True
    return any(marker in sample for marker in _STREAMLIT_INDEX_MARKERS)


def find_all_index_html() -> list[Path]:
    """Search container roots for index.html files and log each hit."""
    found: list[Path] = []
    for root in _scan_roots():
        print(f"[impact-meta] scan root: {root}", flush=True)
        patterns = (
            "**/streamlit/static/index.html",
            "**/streamlit/**/static/index.html",
            "**/static/index.html",
            "**/index.html",
        )
        for pattern in patterns:
            try:
                matches = root.glob(pattern)
            except Exception:  # noqa: BLE001
                continue
            for match in matches:
                # Bound overly broad **/index.html to streamlit-ish paths.
                if pattern == "**/index.html" and "streamlit" not in str(match).lower():
                    continue
                if pattern == "**/static/index.html" and "streamlit" not in str(match).lower():
                    # Still log non-streamlit static shells under /app (rare).
                    if "/app" not in str(match):
                        continue
                found.append(match)

    files = _unique_files(found)
    print(f"[impact-meta] discovered {len(files)} index.html candidate(s)", flush=True)
    for path in files:
        kind = "streamlit-shell" if _looks_like_streamlit_shell(path) else "other"
        print(f"[impact-meta] candidate [{kind}]: {path}", flush=True)
    return files


def find_streamlit_index_html_paths() -> list[Path]:
    """Streamlit shell index.html files, served path first."""
    served = served_streamlit_index_html()
    shells: list[Path] = []
    if served is not None:
        shells.append(served)
    for path in find_all_index_html():
        if served is not None and path.resolve() == served.resolve():
            continue
        if _looks_like_streamlit_shell(path):
            shells.append(path)
    return _unique_files(shells)


def find_streamlit_index_html() -> Path | None:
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


def _verify_file_contains_meta(path: Path, *, role: str) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] VERIFY FAIL ({role}): cannot read {path} ({exc})", flush=True)
        return False
    present = IMPACT_META_TAG in text or _meta_present(text)
    if present:
        line = next(
            (ln.strip() for ln in text.splitlines() if IMPACT_META_NAME in ln),
            IMPACT_META_TAG,
        )
        print(f"[impact-meta] VERIFY OK ({role}): string present in {path}", flush=True)
        print(f"[impact-meta] VERIFY LINE ({role}): {line}", flush=True)
        # Exact-string check called out explicitly for Railway logs.
        exact = IMPACT_META_TAG in text
        print(
            f"[impact-meta] VERIFY EXACT_TAG ({role}): {'YES' if exact else 'NO'}",
            flush=True,
        )
        return True
    print(f"[impact-meta] VERIFY FAIL ({role}): tag missing in {path}", flush=True)
    print(f"[impact-meta] EXPECTED: {IMPACT_META_TAG}", flush=True)
    return False


def _patch_one(path: Path, *, role: str) -> bool:
    try:
        html = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL ({role}): cannot read {path} ({exc})", flush=True)
        return False

    if _meta_present(html):
        print(f"[impact-meta] OK ({role}): already present in {path}", flush=True)
        return _verify_file_contains_meta(path, role=role)

    updated = _insert_meta_in_head(html)
    if updated is None:
        print(f"[impact-meta] FAIL ({role}): no </head> in {path}", flush=True)
        return False

    try:
        path.write_text(updated, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL ({role}): cannot write {path} ({exc})", flush=True)
        return False

    print(f"[impact-meta] OK ({role}): inserted into {path}", flush=True)
    print(f"[impact-meta] INSERTED TAG ({role}): {IMPACT_META_TAG}", flush=True)
    return _verify_file_contains_meta(path, role=role)


def ensure_impact_meta(*, strict: bool = False) -> bool:
    """Patch the served Streamlit index.html (and other shells) then verify."""
    served = served_streamlit_index_html()
    if served is None:
        print("[impact-meta] FAIL: could not resolve served Streamlit index.html", flush=True)
        if strict:
            raise SystemExit(1)
        return False

    # Always log full candidate scan for Railway debugging.
    _ = find_all_index_html()

    ok_served = _patch_one(served, role="SERVED")
    # Also patch any additional streamlit shells discovered.
    for path in find_streamlit_index_html_paths():
        if path.resolve() == served.resolve():
            continue
        _patch_one(path, role="COPY")

    if ok_served:
        print(
            f"[impact-meta] VERIFY PASS: browser-served file is {served}",
            flush=True,
        )
        return True

    print(
        f"[impact-meta] VERIFY FAIL: browser-served file missing meta: {served}",
        flush=True,
    )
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
