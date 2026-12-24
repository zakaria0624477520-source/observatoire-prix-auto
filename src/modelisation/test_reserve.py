"""Évaluation rétrospective sur les familles réservées historiques."""
import sys
import numpy as np
import pandas as pd
from train import DATA, prepare, fit, cols, TARGET

def main():
    df, train = prepare()
    test = df.loc[df.split == 'holdout']
    if len(test) != 193 or set(test.family) & set(train.family):
        raise ValueError('Partition inattendue')
    previous = pd.read_csv(sys.argv[1])
    result = test[['source_id','family',TARGET]].copy()
    result['CatBoost_28'] = fit(train,'MAE').predict(test[cols])
    result = result.merge(previous[['source_id',TARGET,'CatBoost']],
                          on=['source_id',TARGET],validate='one_to_one')
    if len(result) != len(test):
        raise ValueError('Test historique non concordant')
    scores = []
    for label, subset in [('Tous',result),('Moins de 1 million',result[result[TARGET]<1e6]),
                          ('1 million et plus',result[result[TARGET]>=1e6])]:
        for name in ['CatBoost','CatBoost_28']:
            err = subset[name]-subset[TARGET]
            scores.append(dict(segment=label,n=len(subset),modele=name,
                               mae=err.abs().mean(),rmse=np.sqrt((err**2).mean())))
    table = pd.DataFrame(scores)
    print(table.round().to_string(index=False))
    table.to_csv(DATA/'scores_test_reserve.csv',index=False)
    result.to_csv(DATA/'predictions_test_reserve.csv',index=False)

if __name__ == '__main__':
    main()
