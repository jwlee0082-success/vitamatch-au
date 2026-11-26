#!/usr/bin/env python3
"""Built-in Melbourne / AU retailer locations + nearest-store helpers (no API key)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import quote_plus

# Approximate walking speed used for ETA copy.
WALK_KMH = 4.8

# Known suburbs / postcodes → lat,lng (Melbourne-focused, with a few AU fallbacks).
ORIGIN_COORDS: dict[str, tuple[float, float]] = {
    "docklands vic 3008": (-37.8149, 144.9460),
    "docklands 3008": (-37.8149, 144.9460),
    "docklands": (-37.8149, 144.9460),
    "3008": (-37.8149, 144.9460),
    "melbourne vic 3000": (-37.8136, 144.9631),
    "melbourne 3000": (-37.8136, 144.9631),
    "melbourne cbd": (-37.8136, 144.9631),
    "melbourne": (-37.8136, 144.9631),
    "3000": (-37.8136, 144.9631),
    "southbank vic 3006": (-37.8250, 144.9640),
    "southbank 3006": (-37.8250, 144.9640),
    "southbank": (-37.8250, 144.9640),
    "3006": (-37.8250, 144.9640),
    "south melbourne vic 3205": (-37.8320, 144.9600),
    "south melbourne 3205": (-37.8320, 144.9600),
    "south melbourne": (-37.8320, 144.9600),
    "3205": (-37.8320, 144.9600),
    "carlton vic 3053": (-37.8001, 144.9671),
    "carlton 3053": (-37.8001, 144.9671),
    "carlton": (-37.8001, 144.9671),
    "3053": (-37.8001, 144.9671),
    "fitzroy vic 3065": (-37.7986, 144.9785),
    "fitzroy": (-37.7986, 144.9785),
    "richmond vic 3121": (-37.8197, 145.0021),
    "richmond": (-37.8197, 145.0021),
    "st kilda vic 3182": (-37.8676, 144.9810),
    "st kilda": (-37.8676, 144.9810),
    "sydney nsw 2000": (-33.8688, 151.2093),
    "sydney": (-33.8688, 151.2093),
    "brisbane qld 4000": (-27.4698, 153.0251),
    "brisbane": (-27.4698, 153.0251),
}

DEFAULT_ORIGIN_LABEL = "Docklands VIC 3008"
DEFAULT_ORIGIN_COORDS = ORIGIN_COORDS["docklands vic 3008"]

# Built-in retailer branches near Melbourne CBD / Docklands corridor.
STORES: list[dict[str, float | str]] = [
    # Coles
    {
        "retailer": "Coles",
        "name": "Coles Docklands",
        "address": "677 Collins St, Docklands VIC 3008",
        "lat": -37.8193,
        "lng": 144.9525,
    },
    {
        "retailer": "Coles",
        "name": "Coles Melbourne Central",
        "address": "211 La Trobe St, Melbourne VIC 3000",
        "lat": -37.8102,
        "lng": 144.9628,
    },
    {
        "retailer": "Coles",
        "name": "Coles Southbank",
        "address": "Southgate Ave, Southbank VIC 3006",
        "lat": -37.8205,
        "lng": 144.9648,
    },
    {
        "retailer": "Coles",
        "name": "Coles South Melbourne",
        "address": "Corner Clarendon & Coventry St, South Melbourne VIC 3205",
        "lat": -37.8315,
        "lng": 144.9608,
    },
    {
        "retailer": "Coles",
        "name": "Coles Carlton",
        "address": "150 Lygon St, Carlton VIC 3053",
        "lat": -37.8018,
        "lng": 144.9665,
    },
    # Woolworths
    {
        "retailer": "Woolworths",
        "name": "Woolworths Metro Docklands",
        "address": "838 Collins St, Docklands VIC 3008",
        "lat": -37.8210,
        "lng": 144.9478,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Melbourne Central",
        "address": "211 La Trobe St, Melbourne VIC 3000",
        "lat": -37.8105,
        "lng": 144.9632,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Southbank",
        "address": "3 Southgate Ave, Southbank VIC 3006",
        "lat": -37.8208,
        "lng": 144.9639,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths South Melbourne Market",
        "address": "322 Coventry St, South Melbourne VIC 3205",
        "lat": -37.8324,
        "lng": 144.9579,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Fitzroy",
        "address": "140 Smith St, Fitzroy VIC 3065",
        "lat": -37.8030,
        "lng": 144.9835,
    },
    # Chemist Warehouse
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Melbourne CBD",
        "address": "Level 1, 271 Collins St, Melbourne VIC 3000",
        "lat": -37.8155,
        "lng": 144.9652,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Bourke Street",
        "address": "309 Bourke St, Melbourne VIC 3000",
        "lat": -37.8134,
        "lng": 144.9640,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse South Melbourne",
        "address": "238 Clarendon St, South Melbourne VIC 3205",
        "lat": -37.8302,
        "lng": 144.9568,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Carlton",
        "address": "205 Lygon St, Carlton VIC 3053",
        "lat": -37.8004,
        "lng": 144.9669,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Richmond",
        "address": "300 Bridge Rd, Richmond VIC 3121",
        "lat": -37.8182,
        "lng": 144.9978,
    },
]


@dataclass(frozen=True)
class NearestStore:
    retailer: str
    name: str
    address: str
    distance_km: float
    walk_minutes: int
    maps_url: str


def normalize_place(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def resolve_origin(text: str | None) -> tuple[str, tuple[float, float]]:
    """Map free-text suburb/postcode to coordinates with safe Melbourne fallback."""
    label = (text or "").strip() or DEFAULT_ORIGIN_LABEL
    key = normalize_place(label)

    if key in ORIGIN_COORDS:
        return label, ORIGIN_COORDS[key]

    # Postcode-only match
    m = re.search(r"\b(\d{4})\b", key)
    if m and m.group(1) in ORIGIN_COORDS:
        return label, ORIGIN_COORDS[m.group(1)]

    # Substring / token match against known suburbs
    for known, coords in ORIGIN_COORDS.items():
        if known in key or key in known:
            return label, coords
        known_tokens = set(known.split())
        key_tokens = set(key.split())
        if known_tokens & key_tokens and any(t.isalpha() and len(t) > 3 for t in (known_tokens & key_tokens)):
            return label, coords

    return label, DEFAULT_ORIGIN_COORDS


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = a
    lat2, lon2 = b
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


def walk_minutes_for(km: float) -> int:
    minutes = int(round((km / WALK_KMH) * 60))
    return max(1, minutes)


def maps_directions_url(origin_label: str, destination: str) -> str:
    return (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={quote_plus(origin_label)}"
        f"&destination={quote_plus(destination)}"
        "&travelmode=walking"
    )


def normalize_retailer(name: str | None) -> str:
    text = (name or "").strip().lower()
    if "chemist" in text:
        return "Chemist Warehouse"
    if "woolworth" in text or text == "woolies":
        return "Woolworths"
    if "coles" in text:
        return "Coles"
    return (name or "Store").strip()


def find_nearest_store(
    retailer: str | None,
    origin_text: str | None,
    *,
    catalog: Iterable[dict[str, float | str]] | None = None,
) -> NearestStore | None:
    origin_label, origin_coords = resolve_origin(origin_text)
    wanted = normalize_retailer(retailer)
    pool = list(catalog) if catalog is not None else STORES
    candidates = [s for s in pool if normalize_retailer(str(s["retailer"])) == wanted]
    if not candidates:
        candidates = [s for s in pool if wanted.lower() in str(s["retailer"]).lower()]
    if not candidates:
        return None

    best = None
    best_km = float("inf")
    for store in candidates:
        km = haversine_km(origin_coords, (float(store["lat"]), float(store["lng"])))
        if km < best_km:
            best_km = km
            best = store
    if best is None:
        return None

    dest = f"{best['name']}, {best['address']}"
    return NearestStore(
        retailer=str(best["retailer"]),
        name=str(best["name"]),
        address=str(best["address"]),
        distance_km=round(best_km, 2),
        walk_minutes=walk_minutes_for(best_km),
        maps_url=maps_directions_url(origin_label, dest),
    )
