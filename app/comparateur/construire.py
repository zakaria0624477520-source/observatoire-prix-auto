"""Construire le comparateur international hors ligne."""
import csv
import json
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
    for r in markets:
        for k, v in r.items():
            if v and (k.endswith("url") or k in ("observation_source", "fx_source")) and urlsplit(v).scheme != "https":
                raise ValueError("URL invalide")
    extras = rows("comparaison_austral_ma_fr_es.csv")
    extras.extend(rows("comparaisons.csv"))
    for comparison in sorted({r["comparison_id"] for r in extras}):
        group = [r for r in extras if r["comparison_id"] == comparison]
        if sorted(r["market"] for r in group) != ["ES", "FR", "MA"]:
            raise ValueError("Comparaison incomplète")
        for r in group:
            assert (Decimal(r["original_amount"]) * Decimal(r["mad_per_original_unit"])).quantize(Decimal(".01")) == Decimal(r["mad_amount"])
            assert urlsplit(r["observation_source"]).scheme == "https"
            assert r["currency"] == "MAD" or (r["fx_rate_date"] and urlsplit(r["fx_source"]).scheme == "https")
    data = [markets, json.loads((ROOT / "carte.json").read_text()), extras]
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = (ROOT / "modele.html").read_text(encoding="utf-8")
    (ROOT / "Observatoire.html").write_text(template.replace("__DATA__", payload), encoding="utf-8")
    print(len(markets), "marchés,", len(extras), "relevés complémentaires")


if __name__ == "__main__":
    build()
