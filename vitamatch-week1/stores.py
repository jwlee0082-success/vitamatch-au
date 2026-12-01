#!/usr/bin/env python3
"""Built-in AU retailer locations + nearest-store helpers (browser GPS / suburb — no API key)."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Iterable, Mapping
from urllib.parse import quote_plus

CANONICAL_RETAILERS = ("Chemist Warehouse", "Coles", "Woolworths")

# Approximate speeds used for ETA copy.
WALK_KMH = 4.8
DRIVE_KMH = 28.0  # urban average for short hops

# Never surface interstate "nearby" stores beyond this radius.
MAX_NEARBY_KM = 50.0

# Known suburbs / postcodes → lat,lng (AU-wide). No silent VIC default origin.
ORIGIN_COORDS: dict[str, tuple[float, float]] = {
    # —— Sydney / NSW ——
    "sydney nsw 2000": (-33.8688, 151.2093),
    "sydney 2000": (-33.8688, 151.2093),
    "sydney cbd nsw 2000": (-33.8688, 151.2093),
    "sydney cbd": (-33.8688, 151.2093),
    "sydney": (-33.8688, 151.2093),
    "2000": (-33.8688, 151.2093),
    "surry hills nsw 2010": (-33.8830, 151.2115),
    "surry hills": (-33.8830, 151.2115),
    "2010": (-33.8830, 151.2115),
    "bondi nsw 2026": (-33.8915, 151.2767),
    "bondi": (-33.8915, 151.2767),
    "2026": (-33.8915, 151.2767),
    "parramatta nsw 2150": (-33.8151, 151.0011),
    "parramatta": (-33.8151, 151.0011),
    "2150": (-33.8151, 151.0011),
    "chatswood nsw 2067": (-33.7969, 151.1830),
    "chatswood": (-33.7969, 151.1830),
    "2067": (-33.7969, 151.1830),
    "newtown nsw 2042": (-33.8978, 151.1795),
    "newtown": (-33.8978, 151.1795),
    "2042": (-33.8978, 151.1795),
    # —— Brisbane / QLD ——
    "brisbane qld 4000": (-27.4698, 153.0251),
    "brisbane 4000": (-27.4698, 153.0251),
    "brisbane": (-27.4698, 153.0251),
    "4000": (-27.4698, 153.0251),
    # —— Melbourne / VIC ——
    # Melbourne CBD / inner
    "melbourne cbd vic 3000": (-37.8136, 144.9631),
    "melbourne cbd 3000": (-37.8136, 144.9631),
    "melbourne cbd": (-37.8136, 144.9631),
    "melbourne vic 3000": (-37.8136, 144.9631),
    "melbourne 3000": (-37.8136, 144.9631),
    "melbourne": (-37.8136, 144.9631),
    "3000": (-37.8136, 144.9631),
    "docklands vic 3008": (-37.8149, 144.9460),
    "docklands 3008": (-37.8149, 144.9460),
    "docklands": (-37.8149, 144.9460),
    "3008": (-37.8149, 144.9460),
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
    # SE / outer Melbourne (Casey corridor)
    "clayton vic 3168": (-37.9150, 145.1220),
    "clayton 3168": (-37.9150, 145.1220),
    "clayton": (-37.9150, 145.1220),
    "3168": (-37.9150, 145.1220),
    "oakleigh vic 3166": (-37.8995, 145.0905),
    "oakleigh": (-37.8995, 145.0905),
    "3166": (-37.8995, 145.0905),
    "dandenong vic 3175": (-37.9870, 145.2150),
    "dandenong": (-37.9870, 145.2150),
    "3175": (-37.9870, 145.2150),
    "narre warren vic 3805": (-38.0175, 145.3040),
    "narre warren 3805": (-38.0175, 145.3040),
    "narre warren": (-38.0175, 145.3040),
    "narre warren south vic 3805": (-38.0435, 145.3055),
    "narre warren south 3805": (-38.0435, 145.3055),
    "narre warren south": (-38.0435, 145.3055),
    "3805": (-38.0175, 145.3040),
    "berwick vic 3806": (-38.0305, 145.3450),
    "berwick 3806": (-38.0305, 145.3450),
    "berwick": (-38.0305, 145.3450),
    "3806": (-38.0305, 145.3450),
    "cranbourne vic 3977": (-38.0995, 145.2835),
    "cranbourne": (-38.0995, 145.2835),
    "3977": (-38.0995, 145.2835),
    "pakenham vic 3810": (-38.0720, 145.4850),
    "pakenham": (-38.0720, 145.4850),
    "3810": (-38.0720, 145.4850),
    "fountain gate vic 3805": (-38.0188, 145.3048),
    "fountain gate": (-38.0188, 145.3048),
    "casey central": (-38.0458, 145.3115),
}

# Quick-pick labels — major cities first (never default to a VIC SE suburb).
QUICK_SUBURBS: list[str] = [
    "Sydney NSW 2000",
    "Surry Hills NSW 2010",
    "Parramatta NSW 2150",
    "Bondi NSW 2026",
    "Chatswood NSW 2067",
    "Brisbane QLD 4000",
    "Melbourne CBD VIC 3000",
    "Docklands VIC 3008",
    "Southbank VIC 3006",
    "Carlton VIC 3053",
    "Richmond VIC 3121",
    "St Kilda VIC 3182",
    "Box Hill VIC 3128",
    "Clayton VIC 3168",
    "Dandenong VIC 3175",
    "Narre Warren VIC 3805",
    "Narre Warren South VIC 3805",
    "Berwick VIC 3806",
    "Cranbourne VIC 3977",
    "Footscray VIC 3011",
]

# Human-readable suburb names used only for GPS reverse-ish labelling (unique coords).
_SUBURB_LABEL_COORDS: list[tuple[str, tuple[float, float]]] = [
    ("Sydney NSW 2000", (-33.8688, 151.2093)),
    ("Surry Hills NSW 2010", (-33.8830, 151.2115)),
    ("Parramatta NSW 2150", (-33.8151, 151.0011)),
    ("Bondi NSW 2026", (-33.8915, 151.2767)),
    ("Chatswood NSW 2067", (-33.7969, 151.1830)),
    ("Newtown NSW 2042", (-33.8978, 151.1795)),
    ("Brisbane QLD 4000", (-27.4698, 153.0251)),
    ("Melbourne CBD VIC 3000", (-37.8136, 144.9631)),
    ("Docklands VIC 3008", (-37.8149, 144.9460)),
    ("Carlton VIC 3053", (-37.8001, 144.9671)),
    ("Richmond VIC 3121", (-37.8197, 145.0021)),
    ("St Kilda VIC 3182", (-37.8676, 144.9810)),
    ("Box Hill VIC 3128", (-37.8190, 145.1215)),
    ("Clayton VIC 3168", (-37.9150, 145.1220)),
    ("Dandenong VIC 3175", (-37.9870, 145.2150)),
    ("Narre Warren VIC 3805", (-38.0175, 145.3040)),
    ("Narre Warren South VIC 3805", (-38.0435, 145.3055)),
    ("Berwick VIC 3806", (-38.0305, 145.3450)),
    ("Cranbourne VIC 3977", (-38.0995, 145.2835)),
    ("Footscray VIC 3011", (-37.7997, 144.8996)),
]

# Sentinel — never a real place. UI shows this until GPS / suburb is chosen.
LOCATION_UNSET_LABEL = ""
LOCATION_CHOOSE_KEY = "__choose__"

# Built-in retailer branches across Melbourne + SE Casey corridor.
STORES: list[dict[str, float | str]] = [
    # —— Inner Melbourne ——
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
    # —— SE / Casey ——
    {
        "retailer": "Coles",
        "name": "Coles Casey Central",
        "address": "Cranbourne-Frankston Rd, Narre Warren South VIC 3805",
        "lat": -38.0465,
        "lng": 145.3128,
    },
    {
        "retailer": "Coles",
        "name": "Coles Narre Warren South",
        "address": "400 Pound Rd, Narre Warren South VIC 3805",
        "lat": -38.0508,
        "lng": 145.2985,
    },
    {
        "retailer": "Coles",
        "name": "Coles Fountain Gate",
        "address": "25 Patrick Northeast Dr, Narre Warren VIC 3805",
        "lat": -38.0172,
        "lng": 145.3035,
    },
    {
        "retailer": "Coles",
        "name": "Coles Berwick",
        "address": "80 Clyde Rd, Berwick VIC 3806",
        "lat": -38.0338,
        "lng": 145.3482,
    },
    {
        "retailer": "Coles",
        "name": "Coles Berwick Springs",
        "address": "110 Magid Dr, Berwick VIC 3806",
        "lat": -38.0475,
        "lng": 145.3305,
    },
    {
        "retailer": "Coles",
        "name": "Coles Clayton",
        "address": "180 Clayton Rd, Clayton VIC 3168",
        "lat": -37.9168,
        "lng": 145.1212,
    },
    {
        "retailer": "Coles",
        "name": "Coles Dandenong",
        "address": "255 Lonsdale St, Dandenong VIC 3175",
        "lat": -37.9878,
        "lng": 145.2142,
    },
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
    {
        "retailer": "Woolworths",
        "name": "Woolworths Casey Central",
        "address": "Cranbourne-Frankston Rd, Narre Warren South VIC 3805",
        "lat": -38.0452,
        "lng": 145.3105,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Narre Warren South",
        "address": "Amberly Park Dr, Narre Warren South VIC 3805",
        "lat": -38.0522,
        "lng": 145.3018,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Fountain Gate",
        "address": "25 Patrick Northeast Dr, Narre Warren VIC 3805",
        "lat": -38.0185,
        "lng": 145.3055,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Berwick",
        "address": "102 High St, Berwick VIC 3806",
        "lat": -38.0295,
        "lng": 145.3440,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Berwick Village",
        "address": "1/10 Wilson St, Berwick VIC 3806",
        "lat": -38.0318,
        "lng": 145.3502,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Clayton",
        "address": "245 Clayton Rd, Clayton VIC 3168",
        "lat": -37.9142,
        "lng": 145.1228,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Dandenong",
        "address": "50 Walker St, Dandenong VIC 3175",
        "lat": -37.9865,
        "lng": 145.2160,
    },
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
        "name": "Chemist Warehouse Fountain Gate",
        "address": "25 Patrick Northeast Dr, Narre Warren VIC 3805",
        "lat": -38.0195,
        "lng": 145.3042,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Casey Central",
        "address": "Cranbourne-Frankston Rd, Narre Warren South VIC 3805",
        "lat": -38.0472,
        "lng": 145.3110,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Narre Warren",
        "address": "14 Webb St, Narre Warren VIC 3805",
        "lat": -38.0288,
        "lng": 145.3085,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Berwick",
        "address": "80 Clyde Rd, Berwick VIC 3806",
        "lat": -38.0345,
        "lng": 145.3475,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Berwick Village",
        "address": "28 High St, Berwick VIC 3806",
        "lat": -38.0302,
        "lng": 145.3458,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Docklands",
        "address": "700 Bourke St, Docklands VIC 3008",
        "lat": -37.8188,
        "lng": 144.9485,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Clayton",
        "address": "335 Clayton Rd, Clayton VIC 3168",
        "lat": -37.9175,
        "lng": 145.1205,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Dandenong",
        "address": "230 Lonsdale St, Dandenong VIC 3175",
        "lat": -37.9885,
        "lng": 145.2155,
    },
    # —— Sydney / NSW ——
    {
        "retailer": "Coles",
        "name": "Coles Sydney CBD",
        "address": "388 George St, Sydney NSW 2000",
        "lat": -33.8695,
        "lng": 151.2070,
    },
    {
        "retailer": "Coles",
        "name": "Coles World Square",
        "address": "644 George St, Sydney NSW 2000",
        "lat": -33.8775,
        "lng": 151.2065,
    },
    {
        "retailer": "Coles",
        "name": "Coles Bondi Junction",
        "address": "500 Oxford St, Bondi Junction NSW 2022",
        "lat": -33.8918,
        "lng": 151.2505,
    },
    {
        "retailer": "Coles",
        "name": "Coles Parramatta",
        "address": "159 Church St, Parramatta NSW 2150",
        "lat": -33.8165,
        "lng": 151.0035,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Metro Pitt Street",
        "address": "55 Pitt St, Sydney NSW 2000",
        "lat": -33.8668,
        "lng": 151.2088,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Town Hall",
        "address": "436 Kent St, Sydney NSW 2000",
        "lat": -33.8732,
        "lng": 151.2055,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Bondi Junction",
        "address": "500 Oxford St, Bondi Junction NSW 2022",
        "lat": -33.8925,
        "lng": 151.2498,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Parramatta",
        "address": "159 Church St, Parramatta NSW 2150",
        "lat": -33.8158,
        "lng": 151.0028,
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
        "name": "Chemist Warehouse Bondi Junction",
        "address": "480 Oxford St, Bondi Junction NSW 2022",
        "lat": -33.8912,
        "lng": 151.2512,
    },
    {
        "retailer": "Chemist Warehouse",
        "name": "Chemist Warehouse Parramatta",
        "address": "178 Church St, Parramatta NSW 2150",
        "lat": -33.8162,
        "lng": 151.0042,
    },
    {
        "retailer": "Coles",
        "name": "Coles Brisbane City",
        "address": "140 Ann St, Brisbane City QLD 4000",
        "lat": -27.4685,
        "lng": 153.0265,
    },
    {
        "retailer": "Woolworths",
        "name": "Woolworths Brisbane CBD",
        "address": "210 Queen St, Brisbane City QLD 4000",
        "lat": -27.4692,
        "lng": 153.0248,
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
    """Canonical user origin used for nearest-store matching.

    lat/lng are None until GPS, suburb pick, or manual coords are provided.
    Never invents Melbourne CBD as a silent default.
    """

    label: str
    lat: float | None = None
    lng: float | None = None
    source: str = "unset"  # unset | preset | typed | coords | gps

    @property
    def has_coords(self) -> bool:
        return self.lat is not None and self.lng is not None

    @property
    def coords(self) -> tuple[float, float] | None:
        if not self.has_coords:
            return None
        return (float(self.lat), float(self.lng))  # type: ignore[arg-type]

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


def empty_user_location() -> UserLocation:
    """No place chosen yet — nearest-store matching stays inactive."""
    return UserLocation(label=LOCATION_UNSET_LABEL, lat=None, lng=None, source="unset")


# Back-compat alias (callers that still import default_user_location).
def default_user_location() -> UserLocation:
    return empty_user_location()


def user_location_from_mapping(data: Mapping[str, Any] | None) -> UserLocation | None:
    if not data:
        return None
    label = str(data.get("label") or "").strip()
    source = str(data.get("source") or "unset")
    lat_raw, lng_raw = data.get("lat"), data.get("lng")
    if lat_raw is None or lng_raw is None or lat_raw == "" or lng_raw == "":
        if label:
            return UserLocation(label=label, lat=None, lng=None, source=source or "typed")
        return empty_user_location()
    try:
        lat = float(lat_raw)
        lng = float(lng_raw)
    except (TypeError, ValueError):
        return empty_user_location() if not label else UserLocation(
            label=label, lat=None, lng=None, source=source or "typed"
        )
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return empty_user_location()
    # Reject the old silent Melbourne CBD default masquerading as a real fix.
    if source == "default":
        return empty_user_location()
    nice = label or f"{lat:.5f}, {lng:.5f}"
    return UserLocation(label=nice, lat=lat, lng=lng, source=source or "coords")


def resolve_origin(text: str | None) -> tuple[str, tuple[float, float] | None]:
    """Map free-text suburb/postcode to coordinates. No Melbourne CBD fallback."""
    label = (text or "").strip()
    if not label:
        return "", None
    key = normalize_place(label)

    if key in ORIGIN_COORDS:
        return label, ORIGIN_COORDS[key]

    m = re.search(r"\b(\d{4})\b", key)
    if m and m.group(1) in ORIGIN_COORDS:
        return label, ORIGIN_COORDS[m.group(1)]

    # Prefer longer suburb-name matches (e.g. "narre warren south" before "narre warren").
    best_key = ""
    best_coords: tuple[float, float] | None = None
    for known, coords in ORIGIN_COORDS.items():
        if known in key or key in known:
            if len(known) > len(best_key):
                best_key, best_coords = known, coords
            continue
        known_tokens = set(known.split())
        key_tokens = set(key.split())
        overlap = known_tokens & key_tokens
        if overlap and any(t.isalpha() and len(t) > 3 for t in overlap):
            if len(known) > len(best_key):
                best_key, best_coords = known, coords
    if best_coords is not None:
        return label, best_coords

    return label, None


def resolve_user_location(
    location: UserLocation | Mapping[str, Any] | str | None,
) -> UserLocation:
    """Accept a UserLocation, session dict, suburb string, or None → UserLocation."""
    if isinstance(location, UserLocation):
        return location
    if isinstance(location, Mapping):
        parsed = user_location_from_mapping(location)
        if parsed is not None:
            if parsed.has_coords or parsed.label:
                return parsed
        label = str(location.get("label") or "").strip()
        if label:
            resolved_label, coords = resolve_origin(label)
            if coords is None:
                return UserLocation(
                    label=resolved_label,
                    lat=None,
                    lng=None,
                    source=str(location.get("source") or "typed"),
                )
            return UserLocation(
                label=resolved_label,
                lat=coords[0],
                lng=coords[1],
                source=str(location.get("source") or "typed"),
            )
        return empty_user_location()
    if isinstance(location, str) and location.strip():
        return make_user_location_from_text(location)
    return empty_user_location()


def make_user_location_from_text(text: str | None, *, source: str = "typed") -> UserLocation:
    label, coords = resolve_origin(text)
    if coords is None:
        return UserLocation(label=label, lat=None, lng=None, source=source)
    return UserLocation(label=label, lat=coords[0], lng=coords[1], source=source)


def label_for_gps_coords(lat: float, lng: float) -> str:
    """Best-effort suburb name near GPS fix (for display only — never raw coords)."""
    best_name = ""
    best_km = float("inf")
    for name, coords in _SUBURB_LABEL_COORDS:
        km = haversine_km((lat, lng), coords)
        if km < best_km:
            best_km = km
            best_name = name
    if best_name and best_km <= 25.0:
        return best_name
    return "Near you"


def make_user_location_from_coords(
    lat: float,
    lng: float,
    *,
    label: str | None = None,
    source: str = "coords",
) -> UserLocation:
    nice = (label or "").strip()
    if not nice:
        # Always prefer a suburb-style label — never surface lat/lng in the UI.
        nice = label_for_gps_coords(float(lat), float(lng))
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
    destination: str,
    *,
    dest_coords: tuple[float, float] | None = None,
) -> str:
    """Open Google Maps directions with destination only — device supplies the origin.

    Never hardcodes origin= (no Melbourne Central / GPO / suburb string).
    """
    if dest_coords is not None:
        dest = f"{dest_coords[0]:.6f},{dest_coords[1]:.6f}"
    else:
        dest = quote_plus(destination)
    return f"https://www.google.com/maps/dir/?api=1&destination={dest}"


def _fold_retailer_text(name: str | None) -> str:
    """Lowercase + strip accents/punctuation/spaces for stable brand compares."""
    text = unicodedata.normalize("NFKD", (name or "").strip().lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    spaced = re.sub(r"\s+", " ", text).strip()
    compact = re.sub(r"[^a-z0-9]+", "", spaced)
    return spaced if spaced else compact


def normalize_retailer(name: str | None) -> str:
    """Map deal/store retailer labels onto canonical brand names."""
    spaced = _fold_retailer_text(name)
    compact = re.sub(r"[^a-z0-9]+", "", spaced)
    if (
        "chemist" in spaced
        or compact in {"cw", "chemistwarehouse", "chemmart", "chemistwarehose"}
    ):
        return "Chemist Warehouse"
    if (
        "woolworth" in spaced
        or "woolies" in spaced
        or compact in {"woolworths", "woolies", "woolworth"}
    ):
        return "Woolworths"
    if "coles" in spaced or compact == "coles":
        return "Coles"
    # Keep a readable leftover for debugging; matching will fall back to all stores.
    return (name or "Store").strip() or "Store"


def retailers_match(a: str | None, b: str | None) -> bool:
    """True when two retailer labels resolve to the same canonical brand."""
    na, nb = normalize_retailer(a), normalize_retailer(b)
    if na in CANONICAL_RETAILERS and nb in CANONICAL_RETAILERS:
        return na == nb
    fa, fb = _fold_retailer_text(a), _fold_retailer_text(b)
    ca, cb = re.sub(r"[^a-z0-9]+", "", fa), re.sub(r"[^a-z0-9]+", "", fb)
    if not ca or not cb:
        return False
    return ca == cb or ca in cb or cb in ca


def _stores_sorted_by_distance(
    origin_coords: tuple[float, float],
    candidates: Iterable[dict[str, float | str]],
) -> list[tuple[float, dict[str, float | str]]]:
    """Return (distance_km, store) pairs sorted ascending by Haversine distance."""
    scored: list[tuple[float, dict[str, float | str]]] = []
    for store in candidates:
        try:
            lat = float(store["lat"])
            lng = float(store["lng"])
        except (KeyError, TypeError, ValueError):
            continue
        km = haversine_km(origin_coords, (lat, lng))
        scored.append((km, store))
    scored.sort(key=lambda item: item[0])
    return scored


def _closest_store(
    origin_coords: tuple[float, float],
    candidates: Iterable[dict[str, float | str]],
    *,
    max_km: float | None = MAX_NEARBY_KM,
) -> tuple[dict[str, float | str], float] | None:
    ranked = _stores_sorted_by_distance(origin_coords, candidates)
    if not ranked:
        return None
    best_km, best = ranked[0]
    if max_km is not None and best_km > float(max_km):
        return None
    return best, best_km


def find_nearest_store(
    retailer: str | None,
    origin: UserLocation | Mapping[str, Any] | str | None = None,
    *,
    origin_text: str | None = None,
    catalog: Iterable[dict[str, float | str]] | None = None,
    max_km: float | None = MAX_NEARBY_KM,
) -> NearestStore | None:
    """Pick the closest same-retailer branch within ``max_km`` (default 50 km).

    Sorts every matching branch by Haversine ``distance_km`` ascending and returns
    only the minimum. Returns None when coords are missing or the closest branch
    is farther than ``max_km`` — never invents a VIC fallback for interstate users.
    """
    if origin is None and origin_text is not None:
        origin = origin_text
    user = resolve_user_location(origin)
    if not user.has_coords or user.coords is None:
        return None

    pool = [s for s in (list(catalog) if catalog is not None else STORES) if s]
    if not pool:
        return None

    wanted = normalize_retailer(retailer)
    brand_hits = [s for s in pool if retailers_match(str(s.get("retailer")), wanted)]
    # Also accept raw substring hits after folding (covers odd deal labels).
    if not brand_hits and wanted not in {"Store", ""}:
        folded_wanted = _fold_retailer_text(wanted)
        compact_wanted = re.sub(r"[^a-z0-9]+", "", folded_wanted)
        for s in pool:
            folded = _fold_retailer_text(str(s.get("retailer")))
            compact = re.sub(r"[^a-z0-9]+", "", folded)
            if compact_wanted and (compact_wanted in compact or compact in compact_wanted):
                brand_hits.append(s)

    # Same-retailer only — never fall back to another brand hundreds of km away.
    if not brand_hits:
        return None

    picked = _closest_store(user.coords, brand_hits, max_km=max_km)
    if picked is None:
        return None

    best, best_km = picked
    dest_label = f"{best['name']}, {best['address']}"
    dest_coords = (float(best["lat"]), float(best["lng"]))
    return NearestStore(
        retailer=str(best["retailer"]),
        name=str(best["name"]),
        address=str(best["address"]),
        distance_km=round(best_km, 2),
        walk_minutes=walk_minutes_for(best_km),
        drive_minutes=drive_minutes_for(best_km),
        maps_url=maps_directions_url(dest_label, dest_coords=dest_coords),
        lat=dest_coords[0],
        lng=dest_coords[1],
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
            cache[key] = find_nearest_store(retailer or key, origin)
    return cache


# Legacy names kept so older imports do not break.
DEFAULT_ORIGIN_LABEL = LOCATION_UNSET_LABEL
DEFAULT_ORIGIN_COORDS: tuple[float, float] | None = None
