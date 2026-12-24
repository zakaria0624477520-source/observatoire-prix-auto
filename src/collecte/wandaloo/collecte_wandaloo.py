"""Extract version prices from a saved Wandaloo model page into JSON."""
import argparse
from datetime import date
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = "https://www.wandaloo.com/neuf/"
MODEL = r"[a-z0-9-]+/[a-z0-9-]+/"
EXCLUSIONS = "Prix public hors frais d'immatriculation, peinture métallisée ou taxe de luxe"


class VersionList(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.ul_depth = 0
        self.rows = []
        self.row = None
        self.paragraph = None
        self.anchor = None
        self.detail_text = None
        self.section_text = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = attrs.get("class", "").split()
        if tag == "div" and (self.depth or attrs.get("id") == "version-list"):
            self.depth += 1
        if not self.depth:
            return
        if tag == "ul" and (self.ul_depth or "items" in classes):
            self.ul_depth += 1
        elif tag == "li" and self.ul_depth == 1:
            self.row = {"prices": {}, "detail": [], "links": {}, "promo": False}
        if self.row is None:
            return
        if tag == "p":
            self.paragraph = next((c for c in ("finition", "prix", "prix-promo")
                                   if c in classes), None)
            self.paragraph_text = []
        elif tag == "a":
            link = attrs.get("href", "")
            for key in ("fiche-technique", "prix-cle-en-main"):
                if f"/{key}/" in link:
                    self.row["links"][key] = link
            if self.paragraph == "finition" and "/fiche-technique/" in link:
                self.anchor = []
        elif tag == "span" and "promo" in classes:
            self.row["promo"] = True
        elif tag == "input" and "checkbox-comparatif" in classes:
            self.row["id"] = attrs.get("data-id")
        elif tag == "li" and self.ul_depth == 2:
            self.detail_text = []

    def handle_data(self, data):
        if not self.depth:
            return
        self.section_text.append(data)
        if self.paragraph:
            self.paragraph_text.append(data)
        if self.anchor is not None:
            self.anchor.append(data)
        if self.detail_text is not None:
            self.detail_text.append(data)

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "div":
            self.depth -= 1
        elif tag == "ul" and self.ul_depth:
            self.ul_depth -= 1
        elif tag == "li" and self.row is not None:
            if self.ul_depth == 2:
                if self.detail_text is not None:
                    self.row["detail"].append(" ".join("".join(self.detail_text).split()))
                self.detail_text = None
            elif self.ul_depth == 1:
                if self.row["links"] or "id" in self.row or self.row["prices"]:
                    self.rows.append(self.row)
                self.row = None
        elif tag == "a" and self.anchor is not None:
            self.row["version"] = " ".join("".join(self.anchor).split())
            self.anchor = None
        elif tag == "p" and self.paragraph:
            if self.paragraph in ("prix", "prix-promo"):
                if self.paragraph in self.row["prices"]:
                    raise ValueError("Repeated price field in one version")
                self.row["prices"][self.paragraph] = " ".join("".join(self.paragraph_text).split())
            self.paragraph = None


def mad(text):
    match = re.fullmatch(r"([0-9]{1,3}(?:[. ][0-9]{3})+|[0-9]+)(?: DH \*)?", text)
    if not match:
        raise ValueError(f"Unsupported price format: {text!r}")
    return int(re.sub(r"[. ]", "", match[1]))


def extract(path, url, observed_on):
    if not re.fullmatch(re.escape(ROOT) + MODEL, url):
        raise ValueError("Expected a Wandaloo new-car model URL ending with /")
    raw = path.read_bytes()
    parser = VersionList()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    section = " ".join(" ".join(parser.section_text).split())
    if not parser.rows or "Prix Public" not in section:
        raise ValueError("Version price list not found")
    fee_note = EXCLUSIONS if EXCLUSIONS in section else None
    seen = set()
    records = []
    for row in parser.rows:
        sku = row.get("id")
        if not sku or sku in seen:
            raise ValueError(f"Missing or repeated version ID: {sku}")
        seen.add(sku)
        for kind in ("fiche-technique", "prix-cle-en-main"):
            if not re.fullmatch(re.escape(url + kind + "/") + rf"[a-z0-9-]+/{re.escape(sku)}\.html",
                                row["links"].get(kind, "")):
                raise ValueError(f"{sku}: missing link or model/ID mismatch ({kind})")
        displayed = mad(row["prices"]["prix"])
        previous = row["prices"].get("prix-promo")
        if row["promo"] != (previous is not None):
            raise ValueError(f"{sku}: ambiguous promotion")
        public = mad(previous) if previous is not None else displayed
        if displayed <= 0 or (previous is not None and public <= displayed):
            raise ValueError(f"{sku}: invalid price or discount")
        records.append({
            "source_id": sku, "version": row["version"], "details_raw": row["detail"],
            "technical_url": row["links"]["fiche-technique"],
            "turnkey_url": row["links"]["prix-cle-en-main"],
            "public_mad": public, "promotion_mad": displayed if previous is not None else None,
            "price_text": row["prices"], "catalogue_verified": False,
        })
    return {
        "source": "Wandaloo", "market": "MA", "currency": "MAD", "model_url": url,
        "observed_on": observed_on.isoformat(), "file": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(), "fee_note": fee_note,
        "fee_status": {name: "excluded" if fee_note else "unknown"
                       for name in ("registration", "metallic_paint", "luxury_tax")},
        "taxes": "unknown", "delivery": "unknown", "versions": records,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    cli.add_argument("url")
    cli.add_argument("date", type=date.fromisoformat)
    cli.add_argument("-o", "--output", type=Path, required=True)
    args = cli.parse_args()
    try:
        result = extract(args.capture, args.url, args.date)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        cli.exit(1, f"Extraction stopped: {exc}\n")
    rows = result["versions"]
    print(f"{len(rows)} versions, {sum(r['promotion_mad'] is not None for r in rows)} promotions")
    for row in rows:
        print(row["source_id"], row["version"], row["public_mad"], row["promotion_mad"])


if __name__ == "__main__":
    main()
