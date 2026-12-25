"""Ajouter le bilan de validation à une copie du prototype autonome."""
from pathlib import Path
from html import escape
import pandas as pd
import sys

root = Path(__file__).resolve().parent
data = root.parents[1] / "data" / "modelisation"

def fmt(x):
    return f'{x:,.0f}'.replace(',',' ')
scores = pd.read_csv(data/'scores.csv').groupby('model')[['mae','rmse']].mean()
df = pd.read_csv(data/'predictions.csv')
view = '''<details id="validation28" class="panel detail" style="margin:20px 0">
<summary style="cursor:pointer;font-size:18px"><b>Expérience à 28 variables · Validation croisée</b></summary>
<p>Cette expérience utilise 642 fiches de 224 familles, réparties en cinq plis. Les prix sont ceux du showroom. Aucun nouveau test indépendant.</p>
<h3>MAE et RMSE moyennes en MAD</h3>'''
for name,row in scores.iterrows():
    if name == "RF":
        continue
    view += f'<div class="line"><b>{name}</b><span>{fmt(row.mae)} / {fmt(row.rmse)}</span></div>'
view += '<h3>CatBoost · Erreurs selon le prix observé</h3>'
for label,part in [('Sous 1 million MAD',df[df.price_showroom_mad<1e6]),('Dès 1 million MAD',df[df.price_showroom_mad>=1e6])]:
    view += f'<p>{label} · {len(part)} fiches · erreur absolue moyenne de <b>{fmt(part.abs_error.mean())} MAD</b></p>'
    for family,g in part.groupby('family'):
        view += f'<details><summary style="cursor:pointer">{escape(family)} · {len(g)} fiche(s)</summary>'
        for r in g.itertuples():
            view += f'<p>Fiche {r.source_id} · pli {r.cv_fold+1} · observé {fmt(r.price_showroom_mad)} MAD · prédit {fmt(r.CatBoost)} MAD</p>'
        view += '</details>'
view+='</details>'
(root/'validation.html').write_text(view, encoding='utf8')
