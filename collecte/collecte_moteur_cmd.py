"""Collect Moroccan model listings in a resumable JSON cache. Python 3.11+."""
import argparse
import json
import re
import time
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
import subprocess
import tempfile
from urllib.error import HTTPError

ROOT = "https://www.moteur.ma/fr/neuf/voiture/"


def text(fragment):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def brands(html):
    return sorted(set(re.findall(r'href="' + re.escape(ROOT) + r'([\w-]+)/"', html)))


def models(html, brand):
    result = set()
    for url, card in re.findall(r'<a\s+href="([^"]+)"\s+class="new-vehicle-model-card [^"]*">(.*?)</a>', html, re.S):
        if re.fullmatch(re.escape(ROOT + brand + "/") + r"[\w-]+/", url) and "Dhs" in text(card):
            result.add(url)
    return sorted(result)


def amount(block, tag):
    match = re.search(fr"<{tag}\b[^>]*>(.*?)</{tag}>", block, re.S)
    if not match:
        return None
    raw = text(match[1])
    if not re.fullmatch(r"-?\s*[0-9 ]+ Dhs", raw):
        raise ValueError("Unexpected price: " + raw)
    return int(re.sub(r"\D", "", raw))


def listings(html, url):
    cards = re.findall(r'<li class="[^"]*\bversion-list-item\b[^"]*">(.*?)</li>', html, re.S)
    if not cards:
        raise ValueError("No version cards")
    rows, issues = [], []
    for card in cards:
        try:
            attrs = {k: unescape(v) for k,v in re.findall(r'data-([\w-]+)="([^"]*)"', card)}
            key = attrs["version-id"]
            detail = re.search(r'<a\s+href="([^"]+)"\s+class="version-list-item__info"', card)
            if not detail or not detail[1].startswith(url) or not detail[1].endswith("-"+key+".html"):
                raise ValueError("Inconsistent detail link")
            badges = re.search(r'class="version-badges">(.*?)</div>', card, re.S)
            specs = [text(v) for v in re.findall(r"<span[^>]*>(.*?)</span>", badges[1], re.S)] if badges else []
            price = re.search(r'class="version-list-item__price[^"]*"[^>]*>(.*?)</div>', card, re.S)
            if not price:
                raise ValueError("Missing price block")
            current, reference, discount = [amount(price[1], t) for t in ("strong","del","small")]
            if not current or current <= 0:
                raise ValueError("Missing price")
            flags = []
            promo = "ribbon--promo" in card or reference is not None
            if discount is not None and (reference is None or reference-current != discount):
                flags.append("discount_mismatch")
            if "Manuelle" in specs and re.search(r"\b(?:AT|CVT|DSG|BVA)\d*\b",attrs["version"],re.I):
                flags.append("gearbox_conflict")
            rows.append(dict(source_id=key, brand=attrs["brand"], model=attrs["model"],
                             version=attrs["version"], badges=specs, detail_url=detail[1],
                             price_text=text(price[1]), displayed_mad=current, reference_mad=reference,
                             discount_mad=discount, basis="promotion" if promo else "displayed",
                             catalogue_verified=False, taxes="unknown", registration="unknown",
                             delivery="unknown", flags=flags))
        except (KeyError,ValueError) as exc:
            issues.append(dict(reason=str(exc), card=text(card)))
    return dict(rows=rows, issues=issues)


def fetch(url, path, parse):
    if path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        if cached["url"] != url:
            raise ValueError("Cache URL mismatch")
        return cached["data"]
    captures = {
        ROOT + "toyota/": "moteur_toyota.html",
        ROOT + "toyota/yaris/": "moteur_yaris.html",
        ROOT + "dacia/logan/": "moteur_logan.html",
    }
    saved = captures.get(url)
    if saved and Path(saved).is_file():
        html = Path(saved).read_text(encoding="utf-8-sig")
        metadata = dict(input_file=saved, observed_date="2026-12-07", observed_utc=None)
        print("Saved capture", saved, flush=True)
    else:
        time.sleep(1.5)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "page.html"
            result = subprocess.run(
                ["curl.exe", "--silent", "--show-error", "--location", "--max-time", "30",
                 "--output", str(output), "--write-out", "%{http_code} %{url_effective}", url],
                capture_output=True, encoding="utf-8", errors="replace")
            if result.returncode:
                raise OSError(result.stderr.strip() or "curl failed")
            status, _, effective = result.stdout.partition(" ")
            if status != "200":
                raise HTTPError(url, int(status), "Request rejected", None, None)
            if effective.rstrip("/") != url.rstrip("/"):
                raise ValueError("Redirect to a different page")
            html = output.read_text(encoding="utf-8-sig")
        metadata = dict(observed_utc=datetime.now(timezone.utc).isoformat())
    data = parse(html)
    if not data:
        raise ValueError("No priced models")
    record = dict(url=url, data=data, **metadata)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record,ensure_ascii=False),encoding="utf-8")
    tmp.replace(path)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index",type=Path)
    parser.add_argument("--brands",nargs="+",default=["toyota","dacia","renault"])
    parser.add_argument("--all",action="store_true")
    parser.add_argument("--out",type=Path,default=Path("moteur_collecte"))
    args = parser.parse_args()
    available = brands(args.index.read_text(encoding="utf-8"))
    selected = available if args.all else args.brands
    if not selected or set(selected)-set(available):
        parser.error("Check brand slugs in index: " + ", ".join(available))
    args.out.mkdir(exist_ok=True,parents=True)
    ids = set()
    failures = []
    stop = False
    for brand in selected:
        if stop:
            break
        queue = [ROOT + brand + "/"]
        count = 0
        for url in queue:
            folder = args.out / brand
            folder.mkdir(exist_ok=True)
            try:
                if url == queue[0]:
                    queue.extend(fetch(url,folder/"_models.json",lambda h: models(h,brand)))
                    continue
                data = fetch(url,folder/(url.split("/")[-2]+".json"),lambda h: listings(h,url))
                ids.update(row["source_id"] for row in data["rows"])
                count += len(data["rows"])
                if data["issues"]:
                    failures.append([url, str(len(data["issues"]))+" rejected cards"])
            except (OSError,ValueError) as error:
                failures.append([url,str(error)])
                print(url,error,flush=True)
                if isinstance(error,HTTPError) and error.code in (403,429):
                    stop = True
                    break
        print(brand, count, "listing rows",flush=True)
    (args.out/"issues.json").write_text(json.dumps(failures,indent=2),encoding="utf-8")
    print(len(ids),"distinct listing IDs,",len(failures),"pages requiring review")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
