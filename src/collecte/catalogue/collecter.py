"""Extraire les prix catalogue depuis des captures des sources répertoriées."""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import subprocess
from collections import Counter
from datetime import date
from pathlib import Path

from lxml import html

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[2] / "data" / "catalogue"
PORSCHE = "https://www.porsche.com/middle-east/fr/_morocco_/models/"
PGR = {
    "Dacia": "https://umtrte.com/resources/view/18/",
    "Renault": "https://umtrte.com/resources/view/13/",
}
PRICE_LINE = re.compile(r"^(.+?)\s{2,}(\d{2,3}\s\d{3}),00\s+\d+%")


def label(text):
    return " ".join(text.split())


def body_for_porsche(model, version):
    if model in {"Macan", "Cayenne"}:
        return "SUV"
    if model in {"Panamera", "Taycan"}:
        return "Break" if "Turismo" in version else "Berline"
    if any(name in version for name in ("Cabriolet", "Boxster", "Spyder", "Targa")):
        return "Cabriolet"
    return "Coupé"


def porsche_rows(path, observed):
    document = html.parse(str(path))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    for card in document.xpath('//article[.//*[@data-test="model-card-header_title"]]'):
        version = card.get("aria-label")
        desc = label(card.text_content())
        amount = re.search(r"MAD\s+([\d ]+),00\s+Prix client conseillé", desc)
        power = re.search(r"\d+\s*kW\s*/\s*(\d+)\s*ch", desc)
        characteristics = re.search(r"conseillé\s*(20\d{2})(Essence|Hybride|Électrique)", desc)
        source = next((x for x in card.xpath(".//a/@href") if x.startswith(PORSCHE)), None)
        if not (source and amount and power and characteristics):
            continue
        slug = source.removeprefix(PORSCHE).split("/")[0]
        if slug not in {"911", "718", "taycan", "panamera", "macan", "cayenne"}:
            raise ValueError(source)
        model = {"taycan":"Taycan", "panamera":"Panamera", "macan":"Macan", "cayenne":"Cayenne"}.get(slug,slug)
        manual = "Manuelle" in desc
        automatic = any(t in desc for t in ("Automatique", "automatique", "PDK"))
        gearbox = "Au choix" if manual and automatic else "Manuelle" if manual else "Automatique" if automatic else "Non précisée"
        yield dict(brand="Porsche", model=model, family=f"Porsche/{model}", version=version,
                   model_year=characteristics[1], body=body_for_porsche(model, version),
                   fuel=characteristics[2], gearbox=gearbox, power_ch=int(power[1]),
                   price_catalogue_mad=int(amount[1].replace(" ", "")), observed_on=observed,
                   tariff_period="", basis="Prix client conseillé de base", issuer="Porsche Maroc",
                   source_url=source, document_url=PORSCHE, sha256=digest)


def pgr_rows(path, brand, observed):
    # Les lignes à crédit et au comptant réutilisent le même prix public.
    # On lit une seule grille. La remise et le prix clé en main sont ignorés.
    content = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    top = content.split("AU COMPTANT")[0]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    dacia_groups = (["Logan"]*6 + ["Sandero Streetway"]*5 + ["Sandero Stepway"]*6
                    + ["Duster"]*4 + ["Bigster"]*5 + ["Jogger"]*4)
    matches = [m for line in top.splitlines() if (m := PRICE_LINE.search(line.strip()))]
    if brand == "Dacia" and len(matches) != len(dacia_groups):
        raise ValueError("Structure de la grille Dacia modifiée, vérifier les familles")
    for i, match in enumerate(matches):
        version = label(re.sub(r"^(LOGAN|STREETWAY|STEPWAY|DUSTER|BIGSTER|JOGGER)\s{2,}", "", match[1]))
        if brand == "Dacia":
            model = dacia_groups[i]
        else:
            hit = re.search(r"Clio 6|Captur|Sedan|Kardian|Arkana|Austral|Express|Kangoo|Rafale", version, re.I)
            if not hit:
                raise ValueError(version)
            model = "Mégane Sedan" if hit[0].lower() == "sedan" else hit[0].capitalize()
        # Les tarifs avec un pack et les utilitaires VAN ont leur périmètre propre.
        if re.search(r"\b(pack|van)\b", version, re.I):
            continue
        normalized = version.lower()
        power = re.search(r"\b(\d{2,3})\s*ch\b", normalized)
        if not power:
            power = re.search(r"\b(?:tce|dci|e-tech)\s+(\d{2,3})\b", normalized)
        fuel = "Hybride" if re.search(r"hybrid|e-tech", normalized) else "Diesel" if "dci" in normalized else "Essence" if "tce" in normalized else ""
        if not (power and fuel):
            continue
        if re.search("edc|cvt|x-tronic|hybrid|e-tech", normalized):
            gearbox = "Automatique"
        elif "bvm" in normalized:
            gearbox = "Manuelle"
        else:
            gearbox = "Non précisée"
        if model in {"Logan", "Mégane Sedan"}:
            body = "Berline"
        elif model in {"Clio 6", "Sandero Streetway", "Sandero Stepway"}:
            body = "Citadine"
        elif model in {"Express", "Kangoo", "Jogger"}:
            body = "Monospace"
        else:
            body = "SUV"
        year = re.search(r"\bMY\s*(25|26)\b", version, re.I)
        family = "Sandero" if model.startswith("Sandero ") else model
        yield dict(brand=brand, model=model, family=f"{brand}/{family}", version=version,
                   model_year=f"20{year[1]}" if year else "", body=body, fuel=fuel, gearbox=gearbox,
                   power_ch=int(power[1]), price_catalogue_mad=int(match[2].replace(" ","")),
                   observed_on=observed, tariff_period="2026-11", basis="Prix public TTC avant remise PGR",
                   issuer="Barème PGR diffusé par UMT RTE", source_url=PGR[brand],
                   document_url=PGR[brand], sha256=digest)


def collect(source: Path, observed: str):
    date.fromisoformat(observed)
    rows = list(porsche_rows(source/"porsche.html", observed))
    for brand in PGR:
        rows.extend(pgr_rows(source/f"{brand.lower()}.pdf", brand, observed))
    # Vérification manuelle de l'édition, de la ligne de prix et des caractéristiques.
    with (DATA/"tarifs_brochures.csv").open(encoding="utf-8", newline="") as stream:
        rows.extend(csv.DictReader(stream))
    rows.sort(key=lambda x:(x["brand"], x["model"], x["version"]))
    counts=Counter((r["brand"],r["model"],r["version"],r["model_year"],r["fuel"]) for r in rows)
    if max(counts.values()) != 1:
        raise ValueError([k for k,n in counts.items() if n>1])
    with (DATA/"tarifs_catalogue.csv").open("w", encoding="utf-8", newline="") as stream:
        writer=csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "versions", dict(Counter(r["brand"] for r in rows)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures",type=Path)
    parser.add_argument("--date",required=True,help="Date réelle de capture au format YYYY-MM-DD")
    args=parser.parse_args()
    collect(args.captures, args.date)
