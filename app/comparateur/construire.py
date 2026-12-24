"""Construire le comparateur hors ligne à partir des données de préparation."""
import csv
import json
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "data" / "comparateur"


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=";"))


def build():
    markets = rows("comparaison_sandero_ma_fr_es.csv")
    if sorted(r["market"] for r in markets) != ["ES", "FR", "MA"] or len({r["observed_on"] for r in markets}) != 1:
        raise ValueError("Marchés ou dates incompatibles")
    for r in markets:
        rate = Decimal(r["mad_per_original_unit"])
        if rate <= 0 or (Decimal(r["original_amount"]) * rate).quantize(Decimal(".01")) != Decimal(r["mad_amount"]):
            raise ValueError("Conversion incohérente")
        if r["currency"] == "EUR" and not (r["fx_rate_date"] and r["fx_source"]):
            raise ValueError("Taux incomplet")
    with closing(sqlite3.connect((DATA / "preparation_ma.sqlite").as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        listings = [dict(r) for r in db.execute("""SELECT source,source_id,observed_on,source_url,
          brand_key,model_key,version_raw,fuel,base_mad,promo_mad FROM listing
          ORDER BY brand_key,model_key,version_raw,source""")]
    index = {(r["source"],r["source_id"],r["observed_on"]): r for r in listings}
    pairs = rows("candidats_catalogue_maroc.csv")
    seen = set()
    for p in pairs:
        for source, base, promo in [("moteur","showroom_mad","moteur_discounted_mad"),("wandaloo","public_mad","wandaloo_promo_mad")]:
            key = source,p[source+"_id"],p[source+"_date"]
            r = index[key]
            if key in seen or r["base_mad"] != int(p[base]) or r["promo_mad"] != (int(p[promo]) if p[promo] else None):
                raise ValueError(f"Paire incohérente {key}")
            seen.add(key)
    for r in markets+listings+pairs:
        for k,v in r.items():
            if v and (k.endswith("url") or k in ("observation_source","fx_source")) and urlsplit(v).scheme != "https":
                raise ValueError("URL invalide")
    extras = rows("comparaison_austral_ma_fr_es.csv")
    extras.extend(rows("comparaisons.csv"))
    for comparison in sorted({r["comparison_id"] for r in extras}):
        group = [r for r in extras if r["comparison_id"] == comparison]
        if sorted(r["market"] for r in group)!=["ES","FR","MA"]:
            raise ValueError("Comparaison incomplète")
        for r in group:
            assert (Decimal(r["original_amount"])*Decimal(r["mad_per_original_unit"])).quantize(Decimal(".01")) == Decimal(r["mad_amount"])
            assert urlsplit(r["observation_source"]).scheme=="https"
            assert r["currency"]=="MAD" or (r["fx_rate_date"] and urlsplit(r["fx_source"]).scheme=="https")
    data = [markets,listings,pairs,json.loads((ROOT/"carte.json").read_text()),extras]
    payload = json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    template = (ROOT/"modele.html").read_text(encoding="utf-8")
    (ROOT/"Observatoire.html").write_text(template.replace("__DATA__",payload),encoding="utf-8")
    print(len(markets), "marchés,",len(listings),"annonces,",len(pairs),"paires")


if __name__ == "__main__":
    build()
