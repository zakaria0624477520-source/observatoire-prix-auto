"""Construire l'historique à partir des captures datées du projet."""
import csv
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from sys import argv

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "data" / "historique"


def read_rows(name):
    with (DATA/name).open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream,delimiter=";"))


def observations():
    catalogue = {(r["marque"],r["code_modele"],r["code_version"]):r
                 for r in read_rows("versions_constructeurs.csv")}
    tracked_rows = []
    for page in json.loads((DATA/"dacia_20261206_172114_631535.json").read_text(encoding="utf-8-sig")):
        for offer in page.get("offers",[]):
            key = ("dacia",page["model_code"],offer["manufacturer_version_code"])
            latest = catalogue[key]
            name = "Dacia "+("Logan" if key[1]=="LI1" else "Sandero")+" · "+offer["trim"]+" · "+offer["engine"]
            for day,amount,url,tax in [
                (page["requested_at_utc"][:10],Decimal(offer["amount_minor"])/100,page["url"],offer["tax_status"]),
                (latest["date_observation"],Decimal(latest["depart_mad"]),latest["url"],"unknown")]:
                row = dict(version=name,identifiant="/".join(key),date_releve=day,periode_tarif="",type_prix="Prix de départ",source="Dacia Maroc",
                           url=url,montant_mad=str(amount),taxes=tax,immatriculation="unknown",livraison="unknown")
                tracked_rows.append(row)
                yield row
    names = {r["identifiant"]:r["version"] for r in tracked_rows}
    for path in sorted(DATA.glob("releve_dacia_*.csv")):
        for r in read_rows(path.name):
            if r["statut"] != "observe":
                continue
            key = "/".join(("dacia",r["code_modele"],r["code_version"]))
            yield dict(version=names[key],identifiant=key,date_releve=r["date_releve"][:10],
                       periode_tarif="",type_prix="Prix de départ",source="Dacia Maroc",
                       url=r["url"],montant_mad=r["montant_mad"],taxes="unknown",
                       immatriculation="unknown",livraison="unknown")
    terms={"public_tariff":"Tarif public TTC","published_tariff":"Tarif public TTC","promotion":"Promotion",
           "starting_price":"Prix de départ","showroom":"Prix showroom","public":"Prix public"}
    for r in read_rows("audit_cityray_gla.csv"):
        name=r["model"]+" · "+r["trim"]
        yield dict(version=name,identifiant=name,date_releve=r["observed_on"],periode_tarif=r["tariff_period"],
                   type_prix=terms[r["basis"]],source=r["source"],url=r["source_url"],montant_mad=r["amount_mad"],
                   taxes=r["tax_status"],immatriculation=r["registration_status"],livraison=r["delivery_status"])


def main():
    rows=sorted(observations(),key=lambda r:(r["version"],r["date_releve"],r["source"],r["type_prix"]))
    for row in rows:
        date.fromisoformat(row["date_releve"])
        if Decimal(row["montant_mad"])<=0 or not row["url"].startswith("https://"):
            raise ValueError(row)
    with (DATA/"historique_prix.csv").open("w",newline="",encoding="utf-8-sig") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0],delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    base=Path(argv[1]).read_text(encoding="utf-8")
    if 'id="dealerView"' not in base or 'id="priceHistory"' in base:
        raise ValueError("Fichier attendu : Observatoire_reseau.html")
    addition=(ROOT/"vue.html").read_text(encoding="utf-8").replace("__ROWS__",json.dumps(rows).replace("<",r"\u003c"))
    (ROOT/"Observatoire_historique.html").write_text(base.replace("</html>",addition+"</html>"),encoding="utf-8")
    print(len(rows),"observations",len({r["identifiant"] for r in rows}),"versions")


if __name__=="__main__":
    main()
