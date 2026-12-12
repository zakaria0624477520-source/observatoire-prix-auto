"""Preview saved Moteur.ma price tables. --apply commits one atomic batch."""
import argparse
from contextlib import closing
from datetime import date
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3

BASE = "Prix en showroom"
TOTAL = "Prix clé en main"
DISCOUNT = "Réduction"
FEES = {
    "Frais d'immatriculation": "registration",
    "Frais peinture métallisée": "paint",
    "Taxe de luxe": "luxury_tax",
    "Autres frais": "other",
}


class Detail(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.cars = []
        self.urls = []
        self.table = self.row = self.cell = self.script = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.urls.append(attrs.get("href"))
        elif tag == "script" and attrs.get("type") == "application/ld+json":
            self.script = []
        elif tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag == "td" and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)
        elif self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            doc = json.loads("".join(self.script))
            self.script = None
            items = doc if isinstance(doc, list) else doc.get("@graph", [doc])
            self.cars.extend(x for x in items if x.get("@type") == "Car")
        elif tag == "td" and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def extract(path):
    raw = path.read_bytes()
    page = Detail()
    page.feed(raw.decode("utf-8-sig"))
    page.close()
    car, = page.cars
    url, = page.urls
    offer = car["offers"]
    sku = str(car["sku"])
    if (not sku.isdecimal() or not url.startswith("https://www.moteur.ma/fr/neuf/voiture/")
            or not url.endswith(f"-{sku}.html") or offer["url"] != url
            or offer["priceCurrency"] != "MAD"):
        raise ValueError("Inconsistent listing identity or currency")
    rows, = (t for t in page.tables if any(r and r[0] == BASE for r in t))
    amounts = {}
    text = {}
    for label, value in rows:
        if label in amounts or label not in {BASE, TOTAL, DISCOUNT, *FEES}:
            raise ValueError(f"Unexpected or duplicate price row: {label}")
        if not re.fullmatch(r"-? *(?:[0-9]{1,3}(?: [0-9]{3})+|[0-9]+) Dhs", value):
            raise ValueError(f"Unrecognized MAD amount: {value}")
        amount = int(value.removesuffix(" Dhs").replace(" ", ""))
        if (amount < 0) != (label == DISCOUNT):
            raise ValueError(f"Unexpected sign: {label}")
        amounts[label] = amount
        text[label] = value
    net = amounts[BASE] + amounts.get(DISCOUNT, 0)
    fees = {kind: amounts[key] for key, kind in FEES.items() if key in amounts}
    if net <= 0 or net + sum(fees.values()) != amounts[TOTAL]:
        raise ValueError("Turnkey amount does not reconcile")
    table_only_discount = (
        DISCOUNT in amounts and offer["price"] == amounts[BASE]
        and "priceOriginal" not in offer and "priceDiscountAmount" not in offer
    )
    if ((offer["price"] != net and not table_only_discount)
            or offer.get("priceOriginal", amounts[BASE]) != amounts[BASE]
            or offer.get("priceDiscountAmount", amounts[BASE] - net) != amounts[BASE] - net):
        raise ValueError("Published offer and table disagree")
    quotes = [("showroom", BASE, amounts[BASE], text[BASE])]
    if DISCOUNT in amounts:
        original = f"{text[BASE]} + ({text[DISCOUNT]})" if table_only_discount else str(offer["price"])
        quotes.append(("promotion", "Prix après réduction", net, original))
    quotes.append(("turnkey", TOTAL, amounts[TOTAL], text[TOTAL]))
    evidence = json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(), sku=sku,
                               rows=rows, offer=offer, **({"price_flags": ["discount_table_only"]}
                               if table_only_discount else {})), sort_keys=True, ensure_ascii=False)
    return car, url, quotes, fees, evidence


def import_page(db, day, path):
    car, url, quotes, fees, evidence = extract(path)
    # The pilot enforces unique labels per market. Distinguish equal trim names.
    label = f"{car['name']} [moteur.ma #{car['sku']}]"
    existing = db.execute(
        "SELECT id,label FROM vehicle_version WHERE market='MA' AND label LIKE ?",
        (f"% [moteur.ma #{car['sku']}]",)).fetchall()
    if existing:
        (version, previous), = existing
        if previous != label:
            raise ValueError("Version name changed for this listing ID")
    else:
        version = db.execute(
            "INSERT INTO vehicle_version(market,label,brand,model) VALUES ('MA',?,?,?)",
            (label, car["brand"]["name"], car["model"])).lastrowid
    db.execute("INSERT INTO source(url) VALUES (?) ON CONFLICT(url) DO NOTHING", (url,))
    for basis, title, amount, original in quotes:
        key = (day, version, url, basis)
        prior = db.execute("""SELECT id,amount_minor FROM price_observation
            WHERE observed_on=? AND version_id=? AND source_url=? AND basis=?""", key).fetchall()
        minor = amount * 100
        if prior:
            (oid, old), = prior
            if old != minor:
                raise ValueError(f"Conflicting same-day {basis} price")
        else:
            oid = db.execute("""INSERT INTO price_observation
                (observed_on,version_id,source_url,basis,label,currency,amount_minor,
                 original_text,tax_status,catalogue_verified,mad_minor)
                VALUES (?,?,?,?,?,'MAD',?,?,'unknown',0,?)""",
                (*key, title, minor, original, minor)).lastrowid
        status = "included" if basis == "turnkey" else "excluded"
        charges = {kind: (status, value * 100) for kind, value in fees.items()}
        for kind in ("registration", "delivery"):
            charges.setdefault(kind, ("unknown", None))
        if prior:
            saved = {k: (s, v) for k, s, v in db.execute(
                "SELECT kind,status,amount_minor FROM price_charge WHERE observation_id=?", (oid,))}
            if saved != charges:
                raise ValueError("Conflicting same-day fees")
        else:
            db.executemany("""INSERT INTO price_charge(observation_id,kind,status,amount_minor)
                VALUES (?,?,?,?)""", [(oid, k, *v) for k, v in charges.items()])
        db.execute("""INSERT INTO observation_provenance
            (observation_id,input_file,record_locator,raw_record)
            VALUES (?,?,?,?) ON CONFLICT DO NOTHING""", (oid, path.name, basis, evidence))
    print(label, "MAD", ", ".join(f"{b}={v}" for b, _, v, _ in quotes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("day", type=date.fromisoformat, help="Capture date YYYY-MM-DD")
    parser.add_argument("captures", nargs="+", type=Path)
    parser.add_argument("--apply", action="store_true", help="Commit to the existing database")
    args = parser.parse_args()
    uri = args.database.resolve().as_uri()
    target = uri + "?mode=rw" if args.apply else ":memory:"
    with closing(sqlite3.connect(target, uri=True)) as db:
        if not args.apply:
            with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as source:
                source.backup(db)
        db.execute("PRAGMA foreign_keys=ON")
        tables = ("vehicle_version", "price_observation", "price_charge", "observation_provenance")
        def counts():
            return [db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables]
        with db:
            db.execute("BEGIN IMMEDIATE")
            before = counts()
            for path in args.captures:
                try:
                    import_page(db, args.day.isoformat(), path)
                except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
                    raise ValueError(f"{path}: {exc}") from exc
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Foreign key check failed")
            after = counts()
        print("COMMITTED" if args.apply else "PREVIEW - database unchanged")
        for table, start, end in zip(tables, before, after):
            print(f"{table}: {start} -> {end} (+{end-start})")


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError) as error:
        raise SystemExit(f"Import stopped: {error}")
