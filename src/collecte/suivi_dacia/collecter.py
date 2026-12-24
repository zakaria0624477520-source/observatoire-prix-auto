"""Collecte des tarifs publiés dans les pages modèles marocaines."""
import csv
import hashlib
import json
import re
import subprocess
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
STATE = re.compile(r'window\.APP_STATE\s*=\s*JSON\.parse\(("(?:\\.|[^"\\])*")\);')


def extract(html, url, date):
    match = STATE.search(html.decode('utf-8-sig'))
    if not match:
        raise ValueError("APP_STATE absent")
    data = json.loads(json.loads(match[1]))["page"]["data"]["modelParams"]["data"]
    results = []
    for grade in data["grades"]:
        f = grade.get("finance") or {}
        brand = urlparse(url).hostname.split(".")[1]
        if (f.get("country"), f.get("currency"), f.get("priceType"), f.get("vehicleBrand")) != ("MA", "MAD", "TTC", brand):
            raise ValueError("Conditions à contrôler pour " + grade["label"])
        base = Decimal(f["priceWoOptions"])
        total = Decimal(f["price"])
        if not (0 < base <= total) or not f["versionId"] or not f["versionC"]:
            raise ValueError("Tarif incohérent")
        results.append(dict(marque=brand, modele=f["modelC"], finition=grade["label"],
            version=f["versionC"], code_modele=f["modelSpecCode"], code_version=f["versionId"],
            prix_hors_options_mad=base, prix_configuration_mad=total, supplement_mad=total-base,
            marche="MA", devise="MAD", taux_mad=1, taxes="TTC", immatriculation="inconnu",
            livraison="inconnu", hors_promotion="a_verifier", date_observation=date,
            date_application=data["applicationDate"], tarif=data["tariffNumber"],
            avenant=data["tariffAdditiveNumber"], url=url, sha256=hashlib.sha256(html).hexdigest()))
    if not results:
        raise ValueError("Aucune finition")
    return results


def main():
    from datetime import datetime
    from concurrent.futures import ThreadPoolExecutor
    date = datetime.now().date().isoformat()
    folder = ROOT / date
    folder.mkdir(exist_ok=True)
    urls = (ROOT/"urls.txt").read_text().splitlines()

    def fetch(url):
        path = folder / (urlparse(url).path.split("/")[-1])
        try:
            if not path.exists():
                html = subprocess.check_output(["curl","-fsSL","--max-time","25",url])
                path.write_bytes(html)
            return extract(path.read_bytes(),url,date)
        except (ValueError, KeyError, TypeError, ArithmeticError, OSError, subprocess.CalledProcessError) as exc:
            print(url, str(exc),flush=True)
            return []

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = [row for result in pool.map(fetch,urls) for row in result]
    if not rows:
        raise SystemExit("Aucun tarif extrait")
    with (folder/"tarifs.csv").open("w",encoding="utf-8-sig",newline="") as out:
        writer = csv.DictWriter(out,fieldnames=rows[0],delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print(date,len(rows),"tarifs",len(set(r["url"] for r in rows)),"pages sur",len(urls))


if __name__ == "__main__":
    main()
