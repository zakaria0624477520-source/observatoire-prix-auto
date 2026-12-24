"""Assembler l’interface commune au-dessus des vues du projet."""
import csv
import json
import re
from pathlib import Path
import sys
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent


def rows(path, delimiter=";"):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def counts(data):
    tariff_rows = rows(data / "catalogue" / "tarifs_catalogue.csv", ",")
    dealer_rows = rows(data / "reseau" / "concessions_maroc.csv")
    history_rows = rows(data / "historique" / "historique_prix.csv")
    comparison = data / "comparateur"
    comparison_rows = rows(comparison / "comparaisons.csv") + rows(comparison / "comparaison_austral_ma_fr_es.csv")
    comparison_versions = {r["comparison_id"] for r in comparison_rows}
    return {
        "tarifs": {"count":len(tariff_rows), "detail":f'{len({r["brand"] for r in tariff_rows})} marques documentées'},
        "versions": {"count":len(comparison_versions) + 1, "detail":"Maroc, France et Espagne"},
        "concessions": {"count":len(dealer_rows), "detail":f'{len({r["marque"] for r in dealer_rows})} marques au Maroc'},
        "historique": {"count":len(history_rows), "detail":f'{len({r["identifiant"] for r in history_rows})} versions suivies'},
    }


def build(source, target):
    page = source.read_text(encoding="utf-8")
    # Réutiliser les mêmes pixels dans la carte et la couverture sans gonfler le HTML livré.
    pattern = re.compile(r"const regional=L\.imageOverlay\('(?P<image>data:image/jpeg;base64,[A-Za-z0-9+/=]+)'")
    match = pattern.search(page)
    if match is None:
        raise ValueError("Mosaïque satellite introuvable")
    cover = '<script type="application/x-observatoire-image" data-satellite-cover>' + match["image"] + "</script>"
    page = page[:match.start()] + "const regional=L.imageOverlay(document.querySelector('[data-satellite-cover]').textContent" + page[match.end():]
    page = page.replace("<header>", cover + "<header>", 1)
    css = (ROOT / "theme.css").read_text(encoding="utf-8")
    template = (ROOT / "vue.html").read_text(encoding="utf-8")
    stats = json.dumps(counts(source.parent / "data"), ensure_ascii=False)
    logo = (ROOT / "logo.svg").read_text(encoding="utf-8").strip()
    favicon = '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,' + quote(logo, safe="") + '">'
    if "</head>" in page:
        page = page.replace("</head>", favicon + "</head>", 1)
    script = (ROOT / "interface.js").read_text(encoding="utf-8").replace("__OBSERVATORY_STATS__", stats).replace("__OBSERVATORY_LOGO__", json.dumps(logo, ensure_ascii=False))
    before, ending, after = page.rpartition("</html>")
    if not ending or 'id="priceCatalogue"' not in before:
        raise ValueError("La page source doit contenir le catalogue")
    target.write_text(before+"<style>"+css+"</style>"+template+"<script>"+script+"</script>"+ending+after, encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]),Path(sys.argv[2]))
