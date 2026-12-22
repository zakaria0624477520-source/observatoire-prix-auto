 const view=document.getElementById('estimation'),nav=document.querySelector('nav'),btn=document.createElement('button');
 btn.textContent='Prix showroom';btn.setAttribute('aria-pressed','false');document.querySelector('main').insertBefore(view,document.querySelector('footer'));
 for(const other of nav.children)other.addEventListener('click',()=>{view.hidden=true;btn.setAttribute('aria-pressed','false')});
 nav.append(btn);btn.onclick=()=>{
  for(const id of ['intl','catalog','dealerView','priceHistory'])document.getElementById(id).hidden=true;
  view.hidden=false;for(const other of nav.children)other.setAttribute('aria-pressed',String(other===btn))
 };
const names=['Marque','Carrosserie','Carburant','Boîte','Puissance (ch)','CV fiscaux','Places','Portes','Longueur (mm)','Largeur (mm)','Hauteur (mm)','Masse à vide (kg)','Empattement (mm)','Couple (Nm)','Roues motrices','Technologie','Jantes (pouces)','Écran (pouces)','Toit panoramique','Sièges électriques','Sièges chauffants','Sièges massants','Accès mains libres','Cockpit digital','Caméras 360°','Angle mort','Maintien de voie','Affichage tête haute'];
const get=id=>document.getElementById(id), f=get('form28'), preset=get('preset28'), result=get('out28');
const fields={};
for(const [i,k] of data.cols.entries()){
 const cat=data.cat.includes(k), flag=i>=18, label=document.createElement('label'), el=document.createElement(cat||flag?'select':'input');
 fields[k]=el; label.textContent=names[i]; label.style.minWidth='0';
 el.style.cssText='display:block;width:100%;box-sizing:border-box;padding:9px;margin-top:4px;border:1px solid #a5bfba;border-radius:7px;background:white;color:#163a41';
 if(cat||flag){
   if(flag)el.add(new Option('Non renseigné',''));
   for(const x of flag?[0,1]:data.options[k])el.add(new Option(flag?(x?'Oui':'Non'):x==='?'?'Non renseigné':x,x));
 }else{
   el.type='number';el.step=[4,5,6,7].includes(i)?1:'any';
   [el.min,el.max]=data.ranges[k];el.placeholder=el.min+' – '+el.max;
 }
 el.required=i<8;
 label.append(el);get(i<8?'main28':i<16?'tech28':'eq28').append(label);
}
for(const r of [...data.examples].sort((a,b)=>a.brand.localeCompare(b.brand)||a.model.localeCompare(b.model)))preset.add(new Option(r.brand+' '+r.model+' · '+r.version,r.source_id));
function load(){
 const r=data.examples.find(r=>String(r.source_id)===preset.value);
 if(!r)return;
 for(const k of data.cols)fields[k].value=r[k]??'';
 result.textContent='Cliquez sur Estimer pour calculer le prix.';
}
preset.value='4405';load();preset.onchange=load;
f.oninput=e=>{if(e.target!==preset && e.target!==get('search28')){preset.value='';result.textContent='Caractéristiques modifiées. Relancez le calcul.'}};
f.addEventListener("invalid",e=>{const group=e.target.closest("details");if(group)group.open=true},true);
f.onsubmit=e=>{
 e.preventDefault();
 const num=data.num.map(k=>fields[k].value===''?NaN:Number(fields[k].value)),cat=data.cat.map(k=>fields[k].value);
 const value=predictShowroom(data,num,cat);
 const n=num.filter(Number.isNaN).length+cat.filter(x=>x==='?').length;
 result.textContent=Math.round(value).toLocaleString('fr-FR')+' MAD · '+n+' champ(s) inconnu(s)';
};

const search = get('search28');
const allOptions = Array.from(preset.options).slice(1);
const normalizeText = text => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
search.oninput = () => {
 const words = normalizeText(search.value).trim().split(/\s+/);
 const matches = allOptions.filter(option => {
   const label = normalizeText(option.text);
   return words.every(word => label.includes(word));
 });
 const current = preset.value;
 preset.replaceChildren(preset.options[0], ...matches);
 const available = matches.some(option => option.value === current);
 preset.value = available ? current : '';
 get('matches28').textContent = matches.length + ' résultat(s) · Sélectionnez une fiche pour charger ses valeurs.';
 if (!available) result.textContent = 'Les champs conservent la dernière configuration chargée.';
};
