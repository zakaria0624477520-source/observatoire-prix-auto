"""Comparaison à paramètres et plis fixes, uniquement sur le développement."""
from pathlib import Path
import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "data" / "modelisation"
CAT = ['brand','body_raw','fuel_raw','gearbox_raw']
BASE = CAT + ['power_ch','fiscal_cv','seats_raw','doors_raw']
TECH = ['length_mm','width_mm','height_mm','mass_kg','wheelbase_mm','torque_nm','driven','technology']
EQUIP = ['wheel_in','screen_in','panorama','electric_seats','heated_seats','massage','keyless',
         'digital','camera360','blind_spot','lane_keep','hud']
TARGET = 'price_showroom_mad'

def prepare():
    data = pd.read_csv(DATA/'enrichi.csv')
    part = pd.read_csv(DATA/'partition.csv')
    df = data.merge(part,on=['source_id','family'],validate='one_to_one')
    if len(df)!=835 or df.groupby('family').cv_fold.nunique().max()!=1:
        raise ValueError('Partition incohérente')
    drive = df.drive.fillna('').str.lower()
    df['driven'] = np.select([drive.str.contains('4x4|4×4|4wd|awd|intégrale|4 roues motrices'),
                              drive.str.contains('4x2|2wd|fwd|rwd|traction')],['4WD','2WD'],'?')
    df['technology'] = df.technology.fillna('?')
    train = df.loc[df.split=='train'].copy()
    if len(train)!=642 or set(train.cv_fold)!=set(range(5)):
        raise ValueError('Développement incohérent')
    return df,train

cols=BASE+TECH+EQUIP
cats=CAT+['driven','technology']
nums=[x for x in cols if x not in cats]

def fit(d,loss):
    model=CatBoostRegressor(cat_features=cats,depth=6,iterations=600,learning_rate=.05,random_seed=42,loss_function=loss,verbose=False,thread_count=2,allow_writing_files=False)
    return model.fit(d[cols],d[TARGET])

if __name__=='__main__':
    df,t=prepare()
    p=pd.read_csv(DATA/'predictions.csv')
    assert (p.source_id.values==t.source_id.values).all()
    for k in range(5):
        v=t.cv_fold==k
        p.loc[v.values,'RMSE']=fit(t[~v],'RMSE').predict(t.loc[v,cols])
    for name in ['CatBoost','RMSE']:
        e=(p[name]-p[TARGET]).abs()
        print(name,e.groupby(p.cv_fold).mean().mean(),e.groupby(p[TARGET]>=1e6).mean())
    p.to_csv(DATA/'loss.csv',index=False)
