#!/usr/bin/env python3
"""Built-in Melbourne / AU retailer locations + nearest-store helpers (no API key)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping
from urllib.parse import quote_plus

# Approximate speeds used for ETA copy.
WALK_KMH = 4.8
DRIVE_KMH = 28.0  # urban average for short hops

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
    "fitzroy 3065": (-37.7986, 144.9785),
    "fitzroy": (-37.7986, 144.9785),
    "3065": (-37.7986, 144.9785),
    "richmond vic 3121": (-37.8197, 145.0021),
    "richmond 3121": (-37.8197, 145.0021),
    "richmond": (-37.8197, 145.0021),
    "3121": (-37.8197, 145.0021),
    "st kilda vic 3182": (-37.8676, 144.9810),
    "st kilda 3182": (-37.8676, 144.9810),
    "st kilda": (-37.8676, 144.9810),
    "3182": (-37.8676, 144.9810),
    "brunswick vic 3056": (-37.7665, 144.9610),
    "brunswick": (-37.7665, 144.9610),
    "3056": (-37.7665, 144.9610),
    "footscray vic 3011": (-37.7997, 144.8996),
    "footscray": (-37.7997, 144.8996),
    "3011": (-37.7997, 144.8996),
    "box hill vic 3128": (-37.8190, 145.1215),
    "box hill": (-37.8190, 145.1215),
    "3128": (-37.8190, 145.1215),
    "sydney nsw 2000": (-33.8688, 151.2093),
    "sydney": (-33.8688, 151.2093),
    "2000": (-33.8688, 151.2093),
    "brisbane qld 4000": (-27.4698, 153.0251),
    "brisbane": (-27.4698, 153.0251),
    "4000": (-27.4698, 153.0251),
}

# Quick-pick labels shown in the location UI (canonical suburb/postcode strings).
QUICK_SUBURBS: list[str] = [
    "Melbourne VIC 3000",
    "Docklands VIC 3008",
    "Southbank VIC 3006",
    "Carlton VIC 3053",
    "Fitzroy VIC 3065",
    "Richmond VIC 3121",
    "South Melbourne VIC 3205",
    "St Kilda VIC 3182",
    "Brunswick VIC 3056",
    "Footscray VIC 3011",
    "Box Hill VIC 3128",
    "Sydney NSW 2000",
    "Brisbane QLD 4000",
]

# Soft default when the user has not chosen a place yet (not a hard lock).
DEFAULT_ORIGIN_LABEL = "Melbourne VIC 3000"
DEFAULT_ORIGIN_COORDS = ORIGIN_COORDS["melbourne vic 3000"]

# Built-in retailer branches across inner Melbourne (+ a few interstate anchors).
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
    {
        "retailer": "Coles",
        "name": "Coles Richmond",
        "address": "122 Bridge Rd, Richmond VIC 3121",
        "lat": -37.8178,
        "lng": 144.9965,
    },
    {
        "retailer": "Coles",
        "name": "Coles St Kilda",
        "address": "33 Fitzroy St, St Kilda VIC 3182",
        "lat": -37.8608,
        "lng": 144.9789,
    },
    {
        "retailer": "Coles",
        "name": "Coles Brunswick",
        "address": "420 Sydney Rd, Brunswick VIC 3056",
        "lat": -37.7705,
        "lng": 144.9602,
    },
    {
        "retailer": "Coles",
        "name": "Coles Footscray",
        "address": "1 Hopkins St, Footscray VIC 3011",
        "lat": -37.8005,
        "lng": 144.9008,
    },
    {
        "retailer": "Coles",
        "name": "Coles Box Hill",
        "address": "1 Main St, Box Hill VIC 3128",
        "lat": -37.8198,
        "lng": 145.1232,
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
    {
        "retailer": "Woolworths",
        "name": "Woolworths Richmond",
        "address": "180 Swan St, Richmond VIC 3121",
        "lat": -37.8235,
        "lng": 144.9972,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths St Kilda",
        "address": "166 Acland St, St Kilda VIC 3182",
        "lat": -37.8682,
        "lng": 144.9801,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Brunswick",
        "address": "100 Lygon St, Brunswick East VIC 3057",
        "lat": -37.7690,
        "lng": 144.9705,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Box Hill",
        "address": "17 Market St, Box Hill VIC 3128",
        "lat": -37.8192,
        "lng": 145.1220,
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
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Fitzroy",
        "address": "197 Smith St, Fitzroy VIC 3065",
        "lat": -37.8012,
        "lng": 144.9830,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse St Kilda",
        "address": "147 Barkly St, St Kilda VIC 3182",
        "lat": -37.8670,
        "lng": 144.9808,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Footscray",
        "address": "85 Hopkins St, Footscray VIC 3011",
        "lat": -37.7992,
        "lng": 144.9015,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Box Hill",
        "address": "17 Market St, Box Hill VIC 3128",
        "lat": -37.8195,
        "lng": 145.1218,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Sydney CBD",
        "address": "70 Pitt St, Sydney NSW 2000",
        "lat": -33.8675,
        "lng": 151.2085,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Brisbane CBD",
        "address": "100 Queen St, Brisbane QLD 4000",
        "lat": -27.4705,
        "lng": 153.0235,
    },
]


@dataclass(frozen=True)
class UserLocation:
    """Canonical user origin used for nearest-store matching."""

    label: str
    lat: float
    lng: float
    source: str = "typed"  # preset | typed | coords | gps | default

    @property
    def coords(self) -> tuple[float, float]:
        return (self.lat, self.lng)

    def as_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "lat": self.lat,
            "lng": self.lng,
            "source": self.source,
        }


@dataclass(frozen=True)
class NearestStore:
    retailer: str
    name: str
    address: str
    distance_km: float
    walk_minutes: int
    drive_minutes: int
    maps_url: str
    lat: float = 0.0
    lng: float = 0.0


def normalize_place(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def default_user_location() -> UserLocation:
    lat, lng = DEFAULT_ORIGIN_COORDS
    return UserLocation(
        label=DEFAULT_ORIGIN_LABEL,
        lat=lat,
        lng=lng,
        source="default",
    )


def user_location_from_mapping(data: Mapping[str, Any] | None) -> UserLocation | None:
    if not data:
        return None
    try:
        lat = float(data["lat"])
        lng = float(data["lng"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return None
    label = str(data.get("label") or "").strip() or f"{lat:.5f}, {lng:.5f}"
    source = str(data.get("source") or "coords")
    return UserLocation(label=label, lat=lat, lng=lng, source=source)


def resolve_origin(text: str | None) -> tuple[str, tuple[float, float]]:
    """Map free-text suburb/postcode to coordinates (Melbourne CBD fallback)."""
    label = (text or "").strip() or DEFAULT_ORIGIN_LABEL
    key = normalize_place(label)

    if key in ORIGIN_COORDS:
        return label, ORIGIN_COORDS[key]

    m = re.search(r"\b(\d{4})\b", key)
    if m and m.group(1) in ORIGIN_COORDS:
        return label, ORIGIN_COORDS[m.group(1)]

    for known, coords in ORIGIN_COORDS.items():
        if known in key or key in known:
            return label, coords
        known_tokens = set(known.split())
        key_tokens = set(key.split())
        if known_tokens & key_tokens and any(
            t.isalpha() and len(t) > 3 for t in (known_tokens & key_tokens)
        ):
            return label, coords

    return label, DEFAULT_ORIGIN_COORDS


def resolve_user_location(
    location: UserLocation | Mapping[str, Any] | str | None,
) -> UserLocation:
    """Accept a UserLocation, session dict, suburb string, or None → UserLocation."""
    if isinstance(location, UserLocation):
        return location
    if isinstance(location, Mapping):
        parsed = user_location_from_mapping(location)
        if parsed is not None:
            return parsed
        label = str(location.get("label") or "").strip()
        if label:
            resolved_label, (lat, lng) = resolve_origin(label)
            return UserLocation(
                label=resolved_label,
                lat=lat,
                lng=lng,
                source=str(location.get("source") or "typed"),
            )
    if isinstance(location, str) and location.strip():
        label, (lat, lng) = resolve_origin(location)
        return UserLocation(label=label, lat=lat, lng=lng, source="typed")
    return default_user_location()


def make_user_location_from_text(text: str | None, *, source: str = "typed") -> UserLocation:
    label, (lat, lng) = resolve_origin(text)
    return UserLocation(label=label, lat=lat, lng=lng, source=source)


def make_user_location_from_coords(
    lat: float,
    lng: float,
    *,
    label: str | None = None,
    source: str = "coords",
) -> UserLocation:
    nice = (label or "").strip() or f"{lat:.5f}, {lng:.5f}"
    return UserLocation(label=nice, lat=float(lat), lng=float(lng), source=source)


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


def drive_minutes_for(km: float) -> int:
    minutes = int(round((km / DRIVE_KMH) * 60))
    return max(1, minutes)


def maps_directions_url(
    origin_label: str,
    destination: str,
    *,
    origin_coords: tuple[float, float] | None = None,
) -> str:
    if origin_coords is not None:
        origin = f"{origin_coords[0]:.6f},{origin_coords[1]:.6f}"
    else:
        origin = quote_plus(origin_label)
    return (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={origin}"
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
    origin: UserLocation | Mapping[str, Any] | str | None = None,
    *,
    origin_text: str | None = None,
    catalog: Iterable[dict[str, float | str]] | None = None,
) -> NearestStore | None:
    """Pick the closest branch for a retailer from the built-in store catalog."""
    if origin is None and origin_text is not None:
        origin = origin_text
    user = resolve_user_location(origin)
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
        km = haversine_km(user.coords, (float(store["lat"]), float(store["lng"])))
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
        drive_minutes=drive_minutes_for(best_km),
        maps_url=maps_directions_url(user.label, dest, origin_coords=user.coords),
        lat=float(best["lat"]),
        lng=float(best["lng"]),
    )


def nearest_store_cache(
    retailers: Iterable[str | None],
    origin: UserLocation | Mapping[str, Any] | str | None,
) -> dict[str, NearestStore | None]:
    """Resolve nearest store once per retailer for a deal grid."""
    cache: dict[str, NearestStore | None] = {}
    for retailer in retailers:
        key = normalize_retailer(retailer) if retailer else "Store"
        if key not in cache:
            cache[key] = find_nearest_store(key, origin)
    return cache
