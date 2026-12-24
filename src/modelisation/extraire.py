"""Extraire les données techniques des captures du 8 décembre."""
import hashlib
import re
import sys
from zipfile import ZipFile
from pathlib import Path
from lxml import html
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "data" / "modelisation"
NUM = {
    'Longueur': ('length_mm','mm',2300,6300),
    'Largeur': ('width_mm','mm',1200,2600),
    'Hauteur': ('height_mm','mm',900,2600),
    'Empattement': ('wheelbase_mm','mm',1500,4200),
    'Poids à vide': ('mass_kg','kg',500,4000),
    'Couple maximal (Nm)': ('torque_nm','nm',40,2000),
    'Taille des jantes': ('wheel_in','pouces',12,25),
    'Taille de l’écran': ('screen_in','pouces',3,60),
}
FLAGS = {'Affichage tête haute':'hud','Caméras 360°':'camera360',
         'Toit panoramique':'panorama','Sièges avant électriques':'electric_seats',
         'Sièges chauffants':'heated_seats','Sièges massants':'massage',
         'Surveillance angle mort':'blind_spot','Accès mains libres':'keyless',
         'Maintien actif dans la voie':'lane_keep','Cockpit digital':'digital'}

def parse(raw):
    row = {'sha256':hashlib.sha256(raw).hexdigest()}
    page = html.fromstring(raw.decode('utf8'))
    for tr in page.xpath('//tr[count(td)=2]'):
        a,b = tr.xpath('./td')
        label,value = (' '.join(c.text_content().split()) for c in (a,b))
        if label in NUM:
            name,unit,lo,hi = NUM[label]
            match = re.fullmatch(r'(\d+(?:[.,]\d+)?)\s*'+unit,value.lower())
            if match:
                x = float(match[1].replace(',','.'))
                if lo <= x <= hi:
                    row[name] = x
        elif label in FLAGS:
            icon = b.xpath('.//i/@class')
            if icon in (['fa fa-check'],['fa fa-times']):
                row[FLAGS[label]] = int(icon == ['fa fa-check'])
        elif label == 'Transmission':
            row['drive'] = value if value not in ('','-') else None
        elif label.startswith('Propulsion'):
            m = re.match(r'Propulsion\s*:\s*(PHEV|HEV|MHEV|BEV|EREV)\b',label)
            if m:
                row['technology'] = m[1]
    return row

if __name__ == '__main__':
    data = pd.read_csv(DATA/'modelisation_showroom.csv')
    with ZipFile(sys.argv[1]) as archive:
        specs = [parse(archive.read(f'2026-12-08/{i}.html')) for i in data.source_id]
    frame = pd.DataFrame(specs)
    print(frame.count(), frame.drive.value_counts().head())
    pd.concat([data,frame],axis=1).to_csv(DATA/'enrichi.csv',index=False)
