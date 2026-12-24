// Evaluation des arbres CatBoost et de leurs statistiques catégorielles.
function predictShowroom(data,numeric,categories) {
    const m=data.model;
    const bins=[];
    for(let i=0;i<m.float_feature_borders.length;i++){
        const borders=m.float_feature_borders[i];
        if(borders.length)bins.push(borders.filter(b=>Math.fround(numeric[m.float_features_index[i]])>b).length);
    }
    const hashes=categories.map(c=>Object.prototype.hasOwnProperty.call(data.hashes,c)?data.hashes[c]:2147483647);
    for(let i=0;i<m.one_hot_cat_feature_index.length;i++){
        let packed=0;
        const idx=m.cat_features_index.indexOf(m.one_hot_cat_feature_index[i]);
        const values=m.one_hot_hash_values[i];
        if(values.length){
            values.forEach((value,j)=>{if(hashes[idx]===value)packed|=j+1});
            bins.push(packed);
        }
    }
    const multiplier=0x4906ba494954cb65n;
    const combine=(a,b)=>BigInt.asUintN(64,multiplier*(a+multiplier*BigInt(b)));
    const ctrValues=[];
    for(const projection of data.projections){
        let hash=0n;
        for(const index of projection.cats)hash=combine(hash,hashes[index]);
        for(const f of projection.bins){
            const matches=f.check_value_equal?bins[f.bin_index]===f.value:bins[f.bin_index]>=f.value;
            hash=combine(hash,Number(matches));
        }
        for(const ctr of projection.ctrs){
            const table=data.tables[ctr.base_hash], bucket=table.index[hash.toString()];
            let numerator=0,denominator=0;
            if(bucket!==undefined){
                if(ctr.base_ctr_type==='Counter'||ctr.base_ctr_type==='FeatureFreq'){
                    numerator=table.totals[bucket];denominator=table.denominator;
                }else if(ctr.base_ctr_type==='Borders'||ctr.base_ctr_type==='Buckets'){
                    const counts=table.totals.slice(bucket*table.classes,(bucket+1)*table.classes);
                    denominator=counts.reduce((a,b)=>a+b,0);
                    numerator=ctr.base_ctr_type==='Buckets'?counts[ctr.target_border_idx]:counts.slice(ctr.target_border_idx+1).reduce((a,b)=>a+b,0);
                }else if(['BinarizedTargetMeanValue','FloatTargetMeanValue'].includes(ctr.base_ctr_type)){
                    numerator=table.means[bucket].sum;denominator=table.means[bucket].count;
                }else throw Error('Type CTR inconnu');
            }
            const value=((numerator+ctr.prior_num)/(denominator+ctr.prior_denom)+ctr.shift)*ctr.scale;
            ctrValues.push(value);
        }
    }
    ctrValues.forEach((value,i)=>bins.push(m.ctr_feature_borders[i].filter(border=>value>border).length));
    if(bins.length!==m.binary_feature_count)throw Error('Dimensions incompatibles');
    let split=0,leaf=0,total=0;
    for(const depth of m.tree_depth){
        let index=0;
        for(let bit=0;bit<depth;bit++,split++){
            const feature=bins[m.tree_split_feature_index[split]];
            if((feature^m.tree_split_xor_mask[split])>=m.tree_split_border[split])index|=1<<bit;
        }
        total+=m.leaf_values[leaf+index][0];leaf+=1<<depth;
    }
    return m.scale*total+m.biases[0];
}
