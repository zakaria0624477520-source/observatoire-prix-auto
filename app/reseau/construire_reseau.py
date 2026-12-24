"""Ajouter la carte aux trois vues de l'Observatoire de décembre 2026."""
import csv
import json
import re
from pathlib import Path
from sys import argv

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "data" / "reseau"
DATE = "2026-12-10"  # date de collecte des deux captures fournies


def locations():
    """Lire les champs géographiques extraits des annuaires Toyota et Geely."""
    return json.loads((DATA / "points_constructeurs.json").read_text(encoding="utf-8"))


def build(source):
    rows = [dict(row, source_coordonnees=row["source"]) for row in locations()]
    with (DATA/"reseau_complementaire.csv").open(encoding="utf-8", newline="") as stream:
        for extra in csv.DictReader(stream, delimiter=";"):
            if extra["statut"] == "affiche":
                extra["latitude"], extra["longitude"] = map(float, (extra["latitude"], extra["longitude"]))
                if not (20 < extra["latitude"] < 37 and -18 < extra["longitude"] < 0):
                    raise ValueError(extra["nom"])
            else:
                extra["latitude"] = extra["longitude"] = None
            rows.append(dict(extra, date_observation="2026-12-12"))
    if len({(r["marque"],r["nom"],r["adresse"]) for r in rows}) != len(rows):
        raise ValueError("Identifiant de site dupliqué")
    with (DATA/"concessions_maroc.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0],delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    page=(ROOT/"reseau.html").read_text(encoding="utf-8")
    for token,filename in [("LEAFLET_CSS","leaflet.css"),("LEAFLET_JS","leaflet.js"),("LAND_DATA","land.json")]:
        page=page.replace(token,(ROOT/filename).read_text(encoding="utf-8"))
    page=page.replace("SITE_DATA",json.dumps(rows).replace("<",r"\u003c"))
    original=source.read_text(encoding="utf-8")
    if original.count("</html>")!=1 or 'id="dealerView"' in original or 'id="catalog"' not in original:
        raise ValueError("Choisir le fichier Observatoire.html de la comparaison Sandero")
    (ROOT/"Observatoire_reseau.html").write_text(original.replace("</html>",page+"</html>"),encoding="utf-8")


if __name__ == "__main__":
    build(Path(argv[1]))
