"""Évaluer le modèle catalogue et ajouter la vue au site statique."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from sklearn.base import clone
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "data" / "catalogue"
CATEGORIES = ["brand", "body", "fuel", "gearbox"]
TARGET = "price_catalogue_mad"
HOLDOUT = {"Dacia/Logan", "Renault/Captur", "Porsche/Macan"}
ALGORITHMS = {
    "Ridge": Ridge(alpha=1),
    "Random Forest": RandomForestRegressor(n_estimators=80, max_depth=6, min_samples_leaf=2,
                                          random_state=42, n_jobs=2),
    "CatBoost": CatBoostRegressor(iterations=220, depth=4, learning_rate=.06, random_seed=42,
                                 verbose=False, allow_writing_files=False, thread_count=2),
}


def encode(rows, categories):
    power = np.log(rows["power_ch"].to_numpy(dtype=float)/100)
    return np.column_stack([power, *[
        (rows[name] == value).to_numpy(dtype=float)
        for name, values in categories.items() for value in values
    ]])


def train(estimator, x, prices, family):
    # Une famille très détaillée ne doit pas dominer une autre par son nombre de finitions.
    counts = family.value_counts()
    weights = family.map(1/counts).to_numpy()
    weights *= len(weights)/weights.sum()
    return clone(estimator).fit(x, np.log(prices), sample_weight=weights)


def errors(observed, predicted, families):
    remaining = np.asarray(observed) - np.asarray(predicted)
    family_mae = pd.Series(np.abs(remaining)).groupby(np.asarray(families)).mean()
    return {"n":len(remaining),"families":len(family_mae),
            "mae":round(float(np.mean(np.abs(remaining)))),
            "rmse":round(float(np.sqrt(np.mean(remaining**2)))),
            "mae_family":round(float(family_mae.mean()))}


def browser_model(model):
    if isinstance(model, Ridge):
        return {"kind":"ridge", "coef":model.coef_.tolist(), "intercept":float(model.intercept_)}
    if isinstance(model, RandomForestRegressor):
        return {"kind":"forest", "trees":[
            {"left":est.tree_.children_left.tolist(),"right":est.tree_.children_right.tolist(),
             "feature":est.tree_.feature.tolist(),"threshold":est.tree_.threshold.tolist(),
             "value":est.tree_.value[:,0,0].tolist()} for est in model.estimators_
        ]}
    with TemporaryDirectory() as directory:
        path = Path(directory)/"model.json"
        model.save_model(str(path),format="json")
        native = json.loads(path.read_text())
    trees = []
    for tree in native["oblivious_trees"]:
        splits = tree["splits"] or []
        if any(s["split_type"] != "FloatFeature" for s in splits):
            raise ValueError("Le modèle web attend uniquement des variables numériques encodées")
        trees.append({"splits":[[s["float_feature_index"], s["border"]] for s in splits],
                      "values":tree["leaf_values"]})
    scale, offsets = native["scale_and_bias"]
    return {"kind":"catboost","trees":trees,"scale":scale,"bias":offsets[0]}


def experiment():
    records = pd.read_csv(DATA/"tarifs_catalogue.csv",keep_default_na=False)
    assert (records[TARGET] > 0).all() and (records.power_ch > 0).all()
    assert records.source_url.str.startswith("https://").all()
    assert records.sha256.str.fullmatch(r"[0-9a-f]{64}").all()
    # Les brochures anciennes ou sans millésime tarifaire restent consultables.
    recent = records.tariff_period.str.startswith("2026") | (
        records.brand.eq("Porsche") & records.observed_on.str.startswith("2026")
    )
    contemporary = records[recent]
    families_per_brand = contemporary.groupby("brand")["family"].transform("nunique")
    sample = contemporary[families_per_brand >= 2].reset_index(drop=True)
    assert set(sample.family) >= HOLDOUT
    dev = sample[~sample.family.isin(HOLDOUT)].reset_index(drop=True)
    test = sample[sample.family.isin(HOLDOUT)].reset_index(drop=True)
    assert not set(dev.family) & set(test.family)
    categories = {key:sorted(dev[key].unique()) for key in CATEGORIES}
    x_dev = encode(dev,categories)
    y_dev = dev[TARGET].to_numpy()
    splits = list(GroupKFold(5).split(dev,groups=dev.family))
    predictions = {}
    scores = {}
    for name, estimator in ALGORITHMS.items():
        estimates = np.empty(len(dev))
        for train_rows, val_rows in splits:
            train_families = dev.family.iloc[train_rows]
            assert not set(train_families) & set(dev.family.iloc[val_rows])
            fitted = train(estimator,x_dev[train_rows], y_dev[train_rows],train_families)
            estimates[val_rows] = np.exp(fitted.predict(x_dev[val_rows]))
        predictions[name] = estimates
        scores[name] = errors(y_dev,estimates,dev.family)

    reference = np.empty(len(dev))
    for train_rows, val_rows in splits:
        medians = dev.iloc[train_rows].groupby("brand")[TARGET].median()
        reference[val_rows] = dev.brand.iloc[val_rows].map(medians).fillna(np.median(y_dev[train_rows]))
    scores["Médiane par marque"] = errors(y_dev,reference,dev.family)
    selected = min(ALGORITHMS,key=lambda name:scores[name]["mae_family"])

    fitted = train(ALGORITHMS[selected],x_dev,y_dev,dev.family)
    x_test = encode(test,categories)
    y_test = test[TARGET].to_numpy()
    test_pred = np.exp(fitted.predict(x_test))
    test_scores = errors(y_test,test_pred,test.family)
    test_by_family = {family:errors(y_test[mask],test_pred[mask],test.family[mask])
                      for family in sorted(HOLDOUT) if (mask := test.family.eq(family)).any()}
    # Permuter chaque variable brute avec un même réordonnancement pour ses indicatrices.
    rng = np.random.default_rng(42)
    perm = {}
    for field in ["power_ch",*CATEGORIES]:
        increases = []
        for _ in range(16):
            shuffled = test.copy()
            shuffled[field] = rng.permutation(test[field])
            shuffled_pred = np.exp(fitted.predict(encode(shuffled,categories)))
            increases.append(float(np.mean(np.abs(y_test-shuffled_pred))-np.mean(np.abs(y_test-test_pred))))
        perm[field] = round(float(np.mean(increases)))

    # Le modèle livré n'a jamais vu les familles du test lors de l'ajustement.
    scope = []
    for key, group in dev.groupby(["brand","body","fuel"]):
        scope.append(dict(zip(("brand","body","fuel"),key),min=int(group.power_ch.min()),
                          max=int(group.power_ch.max()),families=int(group.family.nunique()),
                          gearboxes=sorted(group.gearbox.unique())))
    validation = {"counts":{"references":len(records),"sample":len(sample),
                            "brands":int(sample.brand.nunique()),"families":int(sample.family.nunique()),
                            "dev":len(dev),"test":len(test)},
                  "scores":{k:v for k,v in scores.items() if k!="Random Forest"},"selected":selected,"test":test_scores,
                  "test_by_family":test_by_family,"importance":perm}
    payload = {"records":records.drop(columns=["sha256","document_url"]).to_dict("records"),
               "training":validation,"categories":categories,"scope":scope,"model":browser_model(fitted)}
    verify = {"records":test[CATEGORIES+["power_ch"]].to_dict("records"),"expected":test_pred.tolist()}
    return payload, verify


def build(source, output, checks=None):
    data, verify = experiment()
    json_data = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",",":")).replace("<",r"\u003c")
    template = (ROOT/"vue.html").read_text(encoding="utf-8")
    source = source.read_text(encoding="utf-8")
    before, separator, after = source.rpartition("</html>")
    if not separator or 'id="estimation"' not in source or 'id="priceCatalogue"' in source:
        raise ValueError("La page source doit contenir la vue showroom")
    output.write_text(before + template.replace("__CATALOGUE_DATA__", json_data) + separator + after, encoding="utf-8")
    if checks:
        checks.write_text(json.dumps({"payload":data, "verify":verify},ensure_ascii=False), encoding="utf-8")
    print(json.dumps(data["training"],ensure_ascii=False))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page",type=Path)
    parser.add_argument("sortie",type=Path)
    parser.add_argument("--verification",type=Path)
    args=parser.parse_args()
    build(args.page,args.sortie,args.verification)
