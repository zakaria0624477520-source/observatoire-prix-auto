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

def evaluate():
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
    from sklearn.compose import ColumnTransformer
    from sklearn.pipeline import make_pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler,OneHotEncoder
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.inspection import permutation_importance
    cols = BASE+TECH+EQUIP
    cats = CAT+['driven','technology']
    nums = [x for x in cols if x not in cats]
    out = train[['source_id','family','cv_fold',TARGET]].copy()
    scores, importance = [], []
    for fold in range(5):
        v = train.cv_fold.eq(fold)
        x,y = train.loc[~v,cols],train.loc[~v,TARGET]
        test,actual = train.loc[v,cols],train.loc[v,TARGET]
        prep = ColumnTransformer([('cat',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats),
            ('num',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),nums)])
        models = {'Ridge':make_pipeline(prep,Ridge(alpha=1)),
                  'RF':make_pipeline(prep,RandomForestRegressor(n_estimators=250,min_samples_leaf=2,n_jobs=2,random_state=42)),
                  'CatBoost':CatBoostRegressor(cat_features=cats,depth=6,iterations=600,learning_rate=.05,random_seed=42,loss_function='MAE',verbose=False,thread_count=2,allow_writing_files=False)}
        for name,model in models.items():
            model.fit(x,y)
            pred = model.predict(test)
            out.loc[v,name] = pred
            err = pred-actual
            scores.append(dict(model=name,fold=fold,mae=err.abs().mean(),rmse=np.sqrt((err**2).mean())))
        imp = permutation_importance(models['CatBoost'],test,actual,scoring='neg_mean_absolute_error',random_state=42+fold,n_repeats=5)
        importance.append(pd.Series(imp.importances_mean,index=cols,name=fold))
    scores = pd.DataFrame(scores)
    scores.to_csv(DATA/'scores.csv',index=False)
    print(scores.groupby('model')[['mae','rmse']].mean())
    table = pd.concat(importance,axis=1)
    table['mean'] = table.mean(axis=1)
    table = table.sort_values('mean',ascending=False)
    table.to_csv(DATA/'importance.csv')
    print(table['mean'].head())
    out['abs_error'] = (out.CatBoost-out[TARGET]).abs()
    out.to_csv(DATA/'predictions.csv',index=False)
    print(out.groupby(out[TARGET]>=1000000).abs_error.agg(['size','mean']))
    print(out.groupby('family').abs_error.sum().nlargest(4))
if __name__=='__main__':
    evaluate()
