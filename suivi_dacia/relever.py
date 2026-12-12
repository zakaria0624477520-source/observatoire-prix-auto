"""Relever les prix de départ de neuf versions Dacia déjà suivies."""
import argparse
import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from collecter import STATE

MODELES = {"LI1": "logan-berline", "BI1": "sandero-citadine"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, help="Dossier de captures pour rejouer un relevé")
    parser.add_argument("--sortie", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    with (root / "versions_suivies.csv").open(encoding="utf-8", newline="") as stream:
        tracked = list(csv.DictReader(stream))
    rows = []
    with TemporaryDirectory() as work:
        dest = Path(work)
        for model, slug in MODELES.items():
            url = f"https://www.dacia.ma/notre-gamme/{slug}.html"
            if args.captures:
                blob = (args.captures / f"{slug}.html").read_bytes()
                observed = ""
            else:
                with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as result:
                    blob = result.read()
                observed = datetime.now(ZoneInfo("Africa/Casablanca")).isoformat()
            match = STATE.search(blob.decode("utf-8-sig"))
            if not match:
                raise ValueError(f"Page incompatible avec le collecteur : {url}")
            data = json.loads(json.loads(match[1]))["page"]["data"]["modelParams"]["data"]
            versions = {}
            for grade in data["grades"]:
                finance = grade.get("finance") or {}
                if (finance.get("modelSpecCode"), finance.get("country"), finance.get("currency")) != (model, "MA", "MAD"):
                    raise ValueError(f"Modèle ou marché inattendu : {slug}")
                for version in grade["versions"]:
                    versions[version["code"]] = version["startingPrice"]
            (dest / f"{slug}.html").write_bytes(blob)
            for row in tracked:
                if row["code_modele"] != model:
                    continue
                amount = versions.get(row["code_version"])
                rows.append(dict(**row, date_releve=observed, nature_prix="Prix de départ",
                                 montant_mad=amount if amount is not None else "",
                                 statut="rejeu" if args.captures else ("observe" if amount is not None else "indisponible"),
                                 url=url, sha256=hashlib.sha256(blob).hexdigest()))
        with (dest / "releve.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), delimiter=";")
            writer.writeheader()
            writer.writerows(rows)
        args.sortie.mkdir(parents=True, exist_ok=False)
        for path in dest.iterdir():
            (args.sortie / path.name).write_bytes(path.read_bytes())


if __name__ == "__main__":
    main()
