"""Collect selected Moteur.ma detail pages. Requires importer_moteur.py alongside."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from importer_moteur import extract


def index(folder):
    result = {}
    for path in sorted(folder.glob("*/*.json")):
        if path.name.startswith("_"):
            continue
        for row in json.loads(path.read_text(encoding="utf-8-sig"))["data"]["rows"]:
            sku = str(row["source_id"])
            url = row["detail_url"]
            if not re.fullmatch(r"[0-9]+", sku) or not re.fullmatch(
                rf"https://www\.moteur\.ma/fr/neuf/voiture/[\w./%-]+-{sku}\.html", url
            ):
                raise ValueError(f"Invalid listing URL for {sku}")
            if sku in result and result[sku] != row:
                raise ValueError(f"Conflicting listing ID {sku}")
            result[sku] = row
    return result


def download(url, target):
    time.sleep(2)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        tmp = Path(folder) / "download.html"
        response = subprocess.run(
            ["curl.exe", "-sS", "--max-time", "40", "--output", str(tmp),
             "--write-out", "%{http_code}", url],
            capture_output=True, encoding="utf-8", errors="replace", timeout=50)
        if response.returncode:
            raise OSError(response.stderr.strip() or "curl failed")
        if response.stdout != "200":
            raise OSError(f"HTTP {response.stdout}")
        tmp.replace(target)


def inspect_page(path, row, timestamp):
    car, url, quotes, fees, evidence = extract(path)
    if url != row["detail_url"] or str(car["sku"]) != str(row["source_id"]):
        raise ValueError("Detail page belongs to another listing")
    prices = {basis: amount for basis, _, amount, _ in quotes}
    metadata = json.loads(evidence)
    flags = list(row.get("flags", [])) + metadata.get("price_flags", [])
    if prices.get("promotion", prices["showroom"]) != row["displayed_mad"]:
        flags.append("displayed_price_changed")
    if row.get("reference_mad") != (prices["showroom"] if "promotion" in prices else None):
        flags.append("reference_price_changed")
    if re.search(r"\b(AT|CVT|DSG|DCT|EDC)\b", car["name"], re.I) and (
        str(car.get("vehicleTransmission")).casefold() == "manuelle"
    ):
        flags.append("gearbox_conflict")
    if re.search(r"\b(HEV|PHEV)\b", car["name"], re.I) and (
        str(car.get("fuelType")).casefold() in {"essence", "diesel"}
    ):
        flags.append("hybrid_fuel_review")
    return dict(source_id=str(car["sku"]), url=url, collected_utc=timestamp,
                sha256=metadata["sha256"], name=car["name"],
                listing_badges=row.get("badges"), prices_mad=prices, fees_mad=fees,
                technical_raw={k: car.get(k) for k in (
                    "vehicleModelDate", "bodyType", "fuelType", "vehicleTransmission",
                    "vehicleEngine", "numberOfDoors", "seatingCapacity")},
                flags=sorted(set(flags)), catalogue_verified=False,
                taxes="unknown", delivery="unknown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ids", nargs="+")
    group.add_argument("--all", action="store_true")
    args = parser.parse_args()
    listings = index(args.folder)
    if not listings:
        parser.error("No listings found. Check the folder.")
    ids = list(dict.fromkeys(args.ids or listings))
    missing = set(ids) - listings.keys()
    if missing:
        parser.error(f"Unknown IDs: {sorted(missing)}")
    print(f"{len(listings)} listings indexed, {len(ids)} selected", flush=True)
    checked = flagged = errors = 0
    for sku in ids:
        folder = Path("moteur_details") / datetime.now().date().isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        page = folder / f"{sku}.html"
        report = folder / f"{sku}.json"
        try:
            if not page.exists():
                download(listings[sku]["detail_url"], page)
            timestamp = datetime.fromtimestamp(page.stat().st_mtime, timezone.utc).isoformat()
            data = inspect_page(page, listings[sku], timestamp)
            tmp = report.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(report)
            checked += 1
            flagged += bool(data["flags"])
            print(sku, data["prices_mad"], data["flags"], flush=True)
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors += 1
            print(f"{sku} REVIEW: {exc}", flush=True)
            if str(exc) in {"HTTP 403", "HTTP 429"}:
                break
    print(f"{checked} checked, {flagged} flagged, {errors} errors, "
          f"{len(ids)-checked-errors} pending")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
