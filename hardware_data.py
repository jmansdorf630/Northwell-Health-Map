"""Teladoc TV Pro cart counts from the hardware master CSV."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
CART_CSV = DATA_DIR / "teladoc_carts.csv"

# Master Site (from hardware crosswalk) → hospital name in data.py
MASTER_SITE_TO_HOSPITAL: dict[str, str] = {
    "CCMC": "Cohen Children Medical Center",
    "Glen Cove": "Glen Cove Hospital",
    "Greenwich Village": "Greenwich Village Hospital",
    "Huntington": "Huntington Hospital",
    "Lenox Hill": "Lenox Hill Hospital",
    "LIJ Forest Hills": "LIJ Forest Hills",
    "LIJ Medical Center": "LIJ Medical Center",
    "Mather": "Mather Hospital",
    "NSUH": "North Shore University Hospital",
    "Northern Westchester": "Northern Westchester Hospital",
    "Peconic Bay": "Peconic Bay Medical Center",
    "Phelps Memorial": "Phelps Memorial Hospital",
    "Plainview": "Plainview Hospital",
    "South Shore University": "South Shore Hospital",
    "Staten Island": "Staten Island Hospital",
    "Syosset": "Syosset Hospital",
    "Valley Stream": "LIJ Valley Stream",
}

# Sites with carts but no map pin (shown in sidebar note when non-zero)
UNMAPPED_MASTER_SITES: tuple[str, ...] = (
    "Orzac",
    "Stern",
    "Telehealth Center - 15 Burke",
    "560 Lexington",
)


def _parse_cart_rows() -> list[tuple[str, str]]:
    """Return (master_site, dup_flag) for each cart row."""
    if not CART_CSV.exists():
        return []

    rows: list[tuple[str, str]] = []
    with CART_CSV.open(newline="", encoding="latin-1") as f:
        reader = csv.reader(f)
        for i, row in enumerate(reader):
            if i < 3:
                continue
            if not row or not row[0].strip().isdigit():
                continue
            master = row[5].strip() if len(row) > 5 else ""
            dup = row[6].strip().upper() if len(row) > 6 else ""
            if not master or dup == "DUP":
                continue
            rows.append((master, dup))
    return rows


def teladoc_counts_by_master_site() -> dict[str, int]:
    counts: Counter[str] = Counter()
    for master, _ in _parse_cart_rows():
        counts[master] += 1
    return dict(counts)


def teladoc_counts_by_hospital() -> dict[str, int]:
    by_site = teladoc_counts_by_master_site()
    by_hospital: dict[str, int] = {}
    for site, count in by_site.items():
        hospital = MASTER_SITE_TO_HOSPITAL.get(site)
        if hospital:
            by_hospital[hospital] = by_hospital.get(hospital, 0) + count
    return by_hospital


def unmapped_site_counts() -> dict[str, int]:
    by_site = teladoc_counts_by_master_site()
    return {
        site: by_site[site]
        for site in UNMAPPED_MASTER_SITES
        if by_site.get(site, 0) > 0
    }


def enrich_hospital(hospital: dict, counts: dict[str, int] | None = None) -> dict:
    """Return a copy of the hospital dict with teladoc_devices set."""
    if counts is None:
        counts = teladoc_counts_by_hospital()
    enriched = dict(hospital)
    enriched["teladoc_devices"] = counts.get(hospital["name"], 0)
    return enriched


def enrich_hospitals(hospitals: list[dict]) -> list[dict]:
    counts = teladoc_counts_by_hospital()
    return [enrich_hospital(h, counts) for h in hospitals]


def total_teladoc_devices(hospitals: list[dict]) -> int:
    return sum(h.get("teladoc_devices", 0) for h in hospitals)
