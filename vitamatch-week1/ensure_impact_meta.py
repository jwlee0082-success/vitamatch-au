#!/usr/bin/env python3
"""Find every index.html, patch Streamlit's served shell <head>, verify exact tag.

Target tag (must appear early in <head> for crawlers):
  <meta name='impact-site-verification' value='3997665e-44c6-4071-9961-e0a684f74a3c'>

Used by:
  - Dockerfile build steps (strict)
  - container start (Procfile / CMD)
  - Streamlit app import / main()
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

_STREAMLIT_INDEX_MARKERS = ("streamlit", "stapp", "_stcore", "prerenderready")


def served_streamlit_index_html() -> Path | None:
    """index.html Streamlit serves to the browser (authoritative)."""
    try:
        from streamlit.file_util import get_static_dir

        static_dir = Path(get_static_dir()).resolve()
        index = static_dir / "index.html"
        print(f"[impact-meta] get_static_dir() => {static_dir}", flush=True)
        if index.is_file():
            print(f"[impact-meta] SERVED_BY_STREAMLIT => {index}", flush=True)
            return index
        print(f"[impact-meta] WARN: missing {index}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] WARN: get_static_dir failed ({exc})", flush=True)

    try:
        import streamlit

        index = Path(streamlit.__file__).resolve().parent / "static" / "index.html"
        print(f"[impact-meta] package fallback => {index}", flush=True)
        if index.is_file():
            print(f"[impact-meta] SERVED_BY_STREAMLIT => {index}", flush=True)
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
    env_roots = [
        os.environ.get("VIRTUAL_ENV", ""),
        os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", ""),
        "/app",
        "/usr/local/lib",
        "/usr/lib",
        str(Path.cwd()),
        str(Path(__file__).resolve().parent),
        "/",  # last resort — filtered by patterns
    ]
    for entry in list(site.getsitepackages()) + [site.getusersitepackages()] + list(sys.path) + env_roots:
        if not entry:
            continue
        p = Path(entry)
        try:
            p = p.resolve()
        except Exception:  # noqa: BLE001
            pass
        if not p.exists():
            continue
        if p.is_file():
            p = p.parent
        if p.is_dir():
            roots.append(p)
            for child in p.glob("lib/python*/site-packages"):
                if child.is_dir():
                    roots.append(child)

    seen: set[str] = set()
    out: list[Path] = []
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        # Skip huge scans from filesystem root except via tight patterns later.
        if key == "/":
            continue
        seen.add(key)
        out.append(root)
    return out


def _looks_like_streamlit_shell(path: Path) -> bool:
    try:
        sample = path.read_text(encoding="utf-8", errors="ignore")[:16000].lower()
    except Exception:  # noqa: BLE001
        return False
    if "<head" not in sample or "</head>" not in sample:
        return False
    if "streamlit" in str(path).lower():
        return True
    return any(marker in sample for marker in _STREAMLIT_INDEX_MARKERS)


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


def find_all_index_html() -> list[Path]:
    """Search the environment for index.html and log path + current meta status."""
    found: list[Path] = []
    for root in _scan_roots():
        print(f"[impact-meta] scan root: {root}", flush=True)
        for pattern in (
            "**/streamlit/static/index.html",
            "**/streamlit/**/static/index.html",
            "streamlit/static/index.html",
            "**/static/index.html",
        ):
            try:
                matches = list(root.glob(pattern))
            except Exception as exc:  # noqa: BLE001
                print(f"[impact-meta] scan error {root} {pattern}: {exc}", flush=True)
                continue
            for match in matches:
                if pattern.endswith("**/static/index.html") and "streamlit" not in str(match).lower():
                    if "/app/" not in str(match) and not str(match).startswith("/app/"):
                        continue
                found.append(match)

    # Explicit absolute probes used on Railway Python images.
    for probe in (
        Path("/usr/local/lib"),
        Path("/home"),
        Path("/root"),
        Path("/app"),
    ):
        if not probe.exists():
            continue
        try:
            for match in probe.rglob("streamlit/static/index.html"):
                found.append(match)
        except Exception as exc:  # noqa: BLE001
            print(f"[impact-meta] rglob error {probe}: {exc}", flush=True)

    files = _unique_files(found)
    print(f"[impact-meta] ALL index.html count={len(files)}", flush=True)
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
            has = _meta_present(text)
            shell = _looks_like_streamlit_shell(path)
        except Exception as exc:  # noqa: BLE001
            print(f"[impact-meta] FILE path={path} read_error={exc}", flush=True)
            continue
        print(
            f"[impact-meta] FILE path={path} streamlit_shell={shell} "
            f"meta_present={has} modified_needed={not has}",
            flush=True,
        )
    return files


def find_streamlit_index_html_paths() -> list[Path]:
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


def _remove_existing_impact_metas(html: str) -> str:
    """Drop any prior Impact verification metas so we can place one early in <head>."""
    return re.sub(
        r"\s*<meta\s+[^>]*name\s*=\s*['\"]impact-site-verification['\"][^>]*>\s*",
        "\n",
        html,
        flags=re.IGNORECASE,
    )


def _insert_meta_early_in_head(html: str) -> str | None:
    """Put the Impact meta near the top of <head> (after charset when present)."""
    cleaned = _remove_existing_impact_metas(html)
    head_open = re.search(r"<head[^>]*>", cleaned, flags=re.IGNORECASE)
    if head_open is None:
        return None

    # Prefer immediately after charset meta so crawlers see it in the first KB.
    charset = re.search(
        r"<meta[^>]*charset[^>]*>",
        cleaned[head_open.end() : head_open.end() + 1200],
        flags=re.IGNORECASE,
    )
    if charset:
        insert_at = head_open.end() + charset.end()
    else:
        insert_at = head_open.end()

    return (
        cleaned[:insert_at]
        + f"\n    {IMPACT_META_TAG}\n"
        + cleaned[insert_at:]
    )


def _verify_file_contains_meta(path: Path, *, role: str) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] VERIFY FAIL ({role}): cannot read {path} ({exc})", flush=True)
        return False

    exact = IMPACT_META_TAG in text
    present = exact or _meta_present(text)
    # Also confirm it sits inside <head>…</head>
    head_match = re.search(r"<head[^>]*>(.*?)</head>", text, flags=re.IGNORECASE | re.DOTALL)
    in_head = bool(head_match and IMPACT_META_NAME in head_match.group(1))

    if present:
        line = next(
            (ln.strip() for ln in text.splitlines() if IMPACT_META_NAME in ln),
            IMPACT_META_TAG,
        )
        # Position within file — early head is better for Impact crawlers.
        pos = text.find(IMPACT_META_NAME)
        print(f"[impact-meta] VERIFY OK ({role}): {path}", flush=True)
        print(f"[impact-meta] VERIFY LINE ({role}): {line}", flush=True)
        print(f"[impact-meta] VERIFY EXACT_TAG ({role}): {'YES' if exact else 'NO'}", flush=True)
        print(f"[impact-meta] VERIFY IN_HEAD ({role}): {'YES' if in_head else 'NO'}", flush=True)
        print(f"[impact-meta] VERIFY BYTE_OFFSET ({role}): {pos}", flush=True)
        return exact and in_head

    print(f"[impact-meta] VERIFY FAIL ({role}): tag missing in {path}", flush=True)
    print(f"[impact-meta] EXPECTED: {IMPACT_META_TAG}", flush=True)
    return False


def _patch_one(path: Path, *, role: str) -> bool:
    try:
        html = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL ({role}): cannot read {path} ({exc})", flush=True)
        return False

    # Always rewrite to early-head placement even if a late-head copy exists.
    already_early = False
    if IMPACT_META_TAG in html:
        head_match = re.search(
            r"<head[^>]*>(.*?)</head>", html, flags=re.IGNORECASE | re.DOTALL
        )
        if head_match:
            head_html = head_match.group(1)
            # Consider "early" if it appears before the first stylesheet/script modulepreload burst
            # or within the first 1500 chars of head.
            idx = head_html.find(IMPACT_META_NAME)
            already_early = 0 <= idx <= 1500

    if already_early and _meta_present(html):
        print(f"[impact-meta] OK ({role}): already early in <head>: {path}", flush=True)
        return _verify_file_contains_meta(path, role=role)

    updated = _insert_meta_early_in_head(html)
    if updated is None:
        print(f"[impact-meta] FAIL ({role}): no <head> in {path}", flush=True)
        return False

    try:
        path.write_text(updated, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"[impact-meta] FAIL ({role}): cannot write {path} ({exc})", flush=True)
        return False

    print(f"[impact-meta] OK ({role}): wrote early <head> meta into {path}", flush=True)
    print(f"[impact-meta] INSERTED TAG ({role}): {IMPACT_META_TAG}", flush=True)
    # Re-read from disk for the verification log the user requested.
    return _verify_file_contains_meta(path, role=role)


def ensure_impact_meta(*, strict: bool = False) -> bool:
    """Scan all index.html files, patch served Streamlit shell, verify on disk."""
    print("[impact-meta] === BEGIN ensure_impact_meta ===", flush=True)
    all_files = find_all_index_html()
    served = served_streamlit_index_html()
    if served is None:
        print("[impact-meta] FAIL: could not resolve Streamlit served index.html", flush=True)
        if strict:
            raise SystemExit(1)
        return False

    print(f"[impact-meta] PATCH TARGET (SERVED) => {served}", flush=True)
    ok_served = _patch_one(served, role="SERVED")

    for path in all_files:
        if path.resolve() == served.resolve():
            continue
        if _looks_like_streamlit_shell(path):
            _patch_one(path, role="COPY")
        else:
            print(f"[impact-meta] SKIP non-streamlit index: {path}", flush=True)

    # Final disk proof for the served file.
    final_ok = _verify_file_contains_meta(served, role="SERVED_FINAL")
    if ok_served and final_ok:
        print(f"[impact-meta] VERIFY PASS: SERVED file contains exact tag: {served}", flush=True)
        print("[impact-meta] === END ensure_impact_meta ===", flush=True)
        return True

    print(f"[impact-meta] VERIFY FAIL: SERVED file missing exact tag: {served}", flush=True)
    print("[impact-meta] === END ensure_impact_meta ===", flush=True)
    if strict:
        raise SystemExit(1)
    return False


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    strict = "--strict" in args or "-s" in args
    return 0 if ensure_impact_meta(strict=strict) else 1


if __name__ == "__main__":
    raise SystemExit(main())
