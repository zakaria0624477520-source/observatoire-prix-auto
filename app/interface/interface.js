(() => {
  const statistics = __OBSERVATORY_STATS__;
  const routes = [
    {key:'accueil', label:'Vue d’ensemble', icon:'⌂', section:'obsHome'},
    {key:'comparateur', label:'Carte des prix', name:'Comparaison internationale', icon:'◉', section:'intl'},
    {key:'concessions', label:'Concessions', icon:'⌖', section:'dealerView'},
    {key:'prix-showroom', label:'Prix showroom', icon:'∼', section:'estimation'},
    {key:'prix-catalogue', label:'Prix catalogue', icon:'≋', section:'priceCatalogue'},
  ];
  const header = document.querySelector('header');
  const nav = header.querySelector('nav');
  const main = document.querySelector('main');
  const footer = main.querySelector('footer');
  const pages = [...new Set(routes.map(route=>route.section))];
  const repository = 'https://github.com/zakaria0624477520-source/observatoire-prix-auto';
  const formatNumber = new Intl.NumberFormat('fr-FR',{maximumFractionDigits:0});
  const choose = id => document.getElementById(id);

  function element(tag, className, content) {
    const item = document.createElement(tag);
    if (className) item.className=className;
    if (content) item.textContent=content;
    return item;
  }

  const buttons = Array.from(nav.querySelectorAll('button'));
  if (buttons.length !== routes.length-1) throw new Error('Navigation de l’Observatoire incomplète');
  const homeButton=element('button','',routes[0].label);
  homeButton.type='button';
  nav.prepend(homeButton);
  buttons.unshift(homeButton);
  nav.id='obs-navigation';
  nav.setAttribute('aria-label','Navigation de l’Observatoire');
  const menu=element('button','obs-mobile-menu','Menu');
  menu.type='button';
  menu.setAttribute('aria-label','Menu');
  menu.setAttribute('aria-controls',nav.id);
  menu.setAttribute('aria-expanded','false');
  function showMenu(visible) {
    if (!visible && nav.contains(document.activeElement) && menu.offsetParent) menu.focus({preventScroll:true});
    header.toggleAttribute('data-menu-open',visible);
    menu.setAttribute('aria-expanded',String(visible));
  }
  menu.addEventListener('click',()=>showMenu(!header.hasAttribute('data-menu-open')));
  header.addEventListener('keydown',event=>{
    if (event.key==='Escape' && header.hasAttribute('data-menu-open')) showMenu(false);
  });
  nav.before(menu);

  const brand=element('a','obs-brand');
  brand.href='#accueil';
  const brandName=element('span','obs-brand-title','Observatoire');
  brandName.append(element('small','','Prix automobiles'));
  const brandLogo=element('span','obs-monogram');
  brandLogo.innerHTML=__OBSERVATORY_LOGO__;
  brand.append(brandLogo,brandName);
  brand.firstElementChild.setAttribute('aria-hidden','true');
  header.querySelector('.logo').replaceWith(brand);
  const aside=element('div','obs-sidebar-footer');
  aside.append(element('div','','Projet Data Science'),element('small','','EHTP · 2e année GIS'));
  header.append(aside);

  const top=element('div','obs-topbar');
  const path=element('div','obs-path');
  const locationLabel=element('strong','');
  path.append(element('span','','Observatoire'),element('span','obs-divider','/'),locationLabel);
  const repo=element('a','obs-repo','Sources du projet ↗');
  repo.href=repository;
  repo.target='_blank';
  repo.rel='noopener noreferrer';
  top.append(path,repo);
  main.prepend(top);

  const dashboard=choose('obs-dashboard-template').content.cloneNode(true);
  top.after(dashboard);
  const home=choose('obsHome');
  const homeImage=choose('obs-satellite');
  const satellite=document.querySelector('[data-satellite-cover]');
  if (satellite) homeImage.src=satellite.textContent;
  footer.classList.add('obs-footer');

  for (const [key, value] of Object.entries(statistics)) {
    home.querySelector('[data-metric="'+key+'"]').textContent=formatNumber.format(value.count);
    home.querySelector('[data-detail="'+key+'"]').textContent=value.detail;
  }

  const exampleGroup=[...groups].find(([,rows])=>rows[0].comparison_name?.includes('Austral Techno'));
  if (exampleGroup) {
    const [key,rows]=exampleGroup;
    const bars=choose('obs-bars');
    const amounts=rows.map(row=>Number(row.original_amount)*Number(row.mad_per_original_unit));
    const ceiling=Math.max(...amounts);
    choose('obs-example-title').textContent=rows[0].comparison_name;
    const country={MA:'Maroc',FR:'France',ES:'Espagne'};
    rows.forEach((row,index)=>{
      const display=element('div','obs-bar-row');
      const track=element('div','obs-bar-track');
      const fill=element('span','obs-bar-fill'+(row.market==='MA'?' obs-bar-ma':''));
      fill.style.width=100*amounts[index]/ceiling+'%';
      track.append(fill);
      track.setAttribute('aria-hidden','true');
      display.append(element('span','',country[row.market]),track,
        element('strong','',formatNumber.format(amounts[index])+' MAD'));
      bars.append(display);
    });
    choose('obs-example-button').addEventListener('click',()=>{
      open('comparateur');
      const select=choose('compareVersion');
      select.value=key;
      select.dispatchEvent(new Event('change',{bubbles:true}));
    });
  } else {
    choose('obs-example-title').textContent='Comparer une version';
    choose('obs-example-button').addEventListener('click',()=>open('comparateur'));
  }

  const active = {key:null};
  function open(key, updateUrl=true, moveToTop=true) {
    const route = routes.find(item=>item.key===key) || routes[0];
    const index=routes.indexOf(route);
    if (active.key!==route.key) {
      for (const section of pages) choose(section).hidden=section!==route.section;
      if (index>0) buttons[index].click();
      active.key=route.key;
    }
    // Les vues existantes gardent la responsabilité du rendu de leur contenu.
    // La navigation normalise l’état des boutons après leurs gestionnaires.
    locationLabel.textContent=route.name || route.label;
    for (const [i,button] of buttons.entries()) {
      button.setAttribute('aria-pressed',String(i===index));
      if (i===index) button.setAttribute('aria-current','page');
      else button.removeAttribute('aria-current');
    }
    if (updateUrl && location.hash!=='#'+route.key) history.pushState(null,'','#'+route.key);
    if (moveToTop) window.scrollTo(0,0);
    showMenu(false);
  }

  routes.forEach((route,index)=>{
    const button=buttons[index];
    button.type='button';
    button.classList.add('obs-nav-button');
    if (['comparateur','concessions','prix-showroom'].includes(route.key)) button.classList.add('obs-nav-break');
    const icon=element('span','obs-nav-icon',route.icon);
    icon.setAttribute('aria-hidden','true');
    button.replaceChildren(icon,element('span','',route.label));
    // Traiter une activation utilisateur une fois, puis laisser les vues effectuer leur rendu.
    // Les boutons de la navigation conservent leurs gestionnaires existants.
    button.addEventListener('click',event=>{
      if (!event.isTrusted) return;
      active.key=route.key;
      for (const section of pages) choose(section).hidden=section!==route.section;
      open(route.key);
    });
  });
  home.querySelectorAll('[data-open]').forEach(button=>button.addEventListener('click',()=>open(button.dataset.open)));
  brand.addEventListener('click',event=>{event.preventDefault();open('accueil');});
  window.addEventListener('popstate',()=>open(location.hash.slice(1),false));
  window.addEventListener('hashchange',()=>open(location.hash.slice(1),false));


  const brandLogos = __OBSERVATORY_BRANDS__;
  const normBrand = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  const brandIndex = new Map(Object.entries(brandLogos).map(([name, svg]) => [normBrand(name), {name, svg}]));
  const brandKeys = [...brandIndex.keys()].sort((a, b) => b.length - a.length);
  function detectBrand(text) {
    const clean = normBrand(text);
    for (const key of brandKeys) {
      if (clean === key || clean.startsWith(key + ' ') || clean.startsWith(key + '-') || clean.startsWith(key + '·')) {
        return brandIndex.get(key);
      }
    }
    return null;
  }
  function makeBrandBadge(info) {
    const badge = document.createElement('span');
    badge.className = 'obs-brand-badge';
    badge.dataset.brand = info.name;
    badge.title = info.name;
    badge.setAttribute('aria-hidden', 'true');
    badge.innerHTML = info.svg;
    return badge;
  }
  function decorateHeading(el) {
    if (!el) return;
    const text = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim() || el.textContent.trim();
    const info = detectBrand(text);
    const current = el.querySelector(':scope > .obs-brand-badge');
    if (!info) {
      if (current) current.remove();
      el.classList.remove('obs-has-brand');
      return;
    }
    if (current && current.dataset.brand === info.name) return;
    if (current) current.remove();
    el.prepend(makeBrandBadge(info));
    el.classList.add('obs-has-brand');
  }
  function decorateDealers() {
    document.querySelectorAll('#dealerList article .dLine').forEach(line => {
      if (line.querySelector('.obs-brand-badge')) return;
      const first = line.firstChild;
      if (!first || first.nodeType !== 3) return;
      const info = detectBrand(first.textContent);
      if (!info) return;
      const wrap = document.createElement('span');
      wrap.className = 'dLine-brand';
      wrap.append(makeBrandBadge(info), document.createTextNode(first.textContent));
      line.replaceChild(wrap, first);
    });
  }
  function watchBrand(el, fn) {
    if (!el) return;
    fn();
    new MutationObserver(fn).observe(el, {childList: true, subtree: true, characterData: true});
  }
  decorateHeading(choose('obs-example-title'));
  watchBrand(choose('intlTitle'), () => decorateHeading(choose('intlTitle')));
  watchBrand(choose('ct-reference'), () => decorateHeading(choose('ct-reference')?.firstElementChild));
  watchBrand(choose('dealerList'), decorateDealers);

  document.documentElement.classList.add('obs-dashboard');
  open(location.hash.slice(1),false,false);
})();
