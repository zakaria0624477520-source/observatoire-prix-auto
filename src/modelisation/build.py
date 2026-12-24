"""Exporter les paramètres CatBoost pour l'inférence JavaScript hors ligne."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from catboost import CatBoostRegressor, Pool

from train import ROOT, prepare, fit, cols, nums, cats
UI = ROOT.parents[1] / "app" / "modelisation"

def export():
    df,train=prepare()
    native=fit(train,'MAE')
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"exported.py"
        native.save_model(str(path),format="python",pool=Pool(train[cols],cat_features=cats))
        spec=importlib.util.spec_from_file_location("cat_export",path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        model=module.catboost_model
        # Les clés 64 bits doivent rester des chaînes en JSON (précision JS).
        fields={k:v for k,v in vars(model).items() if not k.startswith("_") and k!="model_ctrs"}
        ctrs=model.model_ctrs
        projections=[]
        for compressed in ctrs.compressed_model_ctrs:
            projection=compressed.projection
            projections.append({
                "cats":projection.transposed_cat_feature_indexes,
                "bins":[vars(b) for b in projection.binarized_indexes],
                "ctrs":[{**vars(ctr),"base_hash":str(ctr.base_hash)} for ctr in compressed.model_ctrs]})
        tables={}
        for hash_value,table in ctrs.ctr_data.learn_ctrs.items():
            tables[str(hash_value)]={"index":{str(k):v for k,v in table.index_hash_viewer.items()},
                                     "classes":table.target_classes_count,"denominator":table.counter_denominator,
                                     "totals":table.ctr_total,"means":[vars(x) for x in table.ctr_mean_history]}
        # Le code Python exporté représente les octets UTF-8 en chaînes Latin-1.
        hashes={k.encode("latin1").decode("utf8"):v for k,v in module.cat_features_hashes.items()}
        result={"model":fields,"projections":projections,"tables":tables,"hashes":hashes,
                'cat':cats,'num':nums,'cols':cols,
                'options':{c:sorted(df[c].unique()) for c in cats},
                'ranges':{c:[float(df[c].min()),float(df[c].max())] for c in nums},
                'examples':json.loads(df[['source_id','brand','model','version']+cols[1:]].to_json(orient='records'))}
        check={'data':result,'expected':native.predict(df[cols]).tolist()}
        return json.dumps(check,ensure_ascii=False,allow_nan=False)
if __name__=='__main__':
    (ROOT/'check.json').write_text(export(),encoding='utf8')
    import sys
    def read(name, folder=ROOT):
        return (folder/name).read_text(encoding='utf8')
    original=Path(sys.argv[1]).read_text(encoding='utf8')
    prefix=original[:original.rindex('</html>')]
    panel=read('validation.html')
    data=json.dumps(json.loads(read('check.json'))['data'],ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    page=prefix+read('panel.html',UI)+panel+'</section><script>\n'+read('predire.js',UI)+'\n(()=>{const data='+data+';\n'+read('form.js',UI)+'\n})();</script></html>'
    (ROOT/'index.html').write_text(page,encoding='utf8')
