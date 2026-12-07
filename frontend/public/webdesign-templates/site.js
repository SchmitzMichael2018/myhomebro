/* Standalone template runtime. Customize site.config.js; no build tools required. */
(() => {
  'use strict';
  const c = window.websiteConfig;
  const root = document.getElementById('site');
  if (!c || !['contractor', 'restaurant'].includes(c.type)) {
    root.textContent = 'Website configuration is missing. Please check site.config.js.';
    return;
  }
  const restaurant = c.type === 'restaurant';
  const designPath = '/webdesign/dashboard?template=' + encodeURIComponent(c.id || '');
  document.body.classList.toggle('template-demo', Boolean(c.demo));
  let menuState = restaurant && c.menuFeedUrl ? 'loading' : 'static';
  if (restaurant && c.menuFeedUrl) c.menu = [];
  const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  function url(value) {
    if (!value) return '';
    try { const parsed = new URL(value, location.href); return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : ''; } catch { return ''; }
  }
  const image = (src, alt, extra = '') => `<img src="${escape(url(src))}" alt="${escape(alt)}" ${extra}>`;
  const link = (href, label, classes = 'button') => `<a class="${classes}" href="${escape(href)}">${escape(label)}</a>`;
  const external = (href, label, classes = 'button') => url(href) ? `<a class="${classes}" href="${escape(url(href))}" target="_blank" rel="noopener noreferrer">${escape(label)} ↗</a>` : '';
  const heading = (eyebrow, title, text = '') => `<div class="page-heading"><p class="eyebrow">${escape(eyebrow)}</p><h1>${escape(title)}</h1>${text ? `<p class="intro">${escape(text)}</p>` : ''}</div>`;
  const pages = restaurant ? [['home','Home'],['menu','Menu'],['about','Our story'],['visit','Visit us'],['contact','Catering & inquiries']] : [['home','Home'],['services','Services'],['gallery','Our work'],['about','About us'],['contact','Request an estimate']];
  for (const [name, value] of Object.entries(c.colors || {})) {
    if (['ink','accent','paper'].includes(name) && /^#[0-9a-f]{6}$/i.test(value)) document.body.style.setProperty(`--${name}`, value);
  }
  document.body.classList.toggle('restaurant', restaurant);
  function footer() {
    const phone = String(c.phone || '').replace(/[^+\d]/g, '');
    const email = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(c.email || '') ? c.email : '';
    return `<footer class="site-footer"><div><span class="wordmark">${escape(c.name)}</span><p>${escape(c.tagline)}</p></div><div>${phone ? link('tel:'+phone,c.phone,'footer-link') : ''}${email ? link('mailto:'+email,email,'footer-link') : ''}<p>${escape(restaurant ? c.address : c.serviceArea)}</p></div><div><p>${c.demo ? 'Fictional business • Demonstration only' : `© ${new Date().getFullYear()} ${escape(c.name)}`}</p>${c.demo ? link(designPath,'Start a website request with this design','footer-link') : ''}</div></footer>`;
  }
  function header(page) {
    return `${c.demo ? `<aside class="demo-ribbon" aria-label="About this template"><div><strong>Example website</strong><span>Explore the sample pages below. We’ll use your brand, photos, and content, and confirm features in your proposal.</span></div>${link(designPath,'Use this design','demo-action')}${link('/webdesign#templates','All templates','demo-gallery')}</aside>` : ''}<a class="skip-link" href="#main">Skip to content</a><header class="site-header"><a href="#home" class="brand"><span class="brand-mark" aria-hidden="true">${escape(c.monogram)}</span><span>${escape(c.name)}<small>${escape(c.descriptor)}</small></span></a><button class="nav-toggle" type="button" aria-expanded="false" aria-controls="navigation">Menu <span aria-hidden="true">☰</span></button><nav id="navigation" aria-label="Main navigation">${pages.map(([id,label]) => `<a href="#${id}" ${page === id ? 'aria-current="page"' : ''}>${escape(label)}</a>`).join('')}</nav></header>`;
  }
  function projectCards(items) {
    return `<div class="project-grid">${items.map((item,i) => `<article class="project-card">${image(item.image,item.alt,'loading="lazy"')}<div><p class="eyebrow">${escape(item.category)}</p><h3>${escape(item.title)}</h3><p>${escape(item.description)}</p></div></article>`).join('')}</div>`;
  }
  function serviceCards() {
    return `<div class="service-grid">${c.services.map((service,i) => `<article><span class="number">0${i+1}</span><h3>${escape(service.title)}</h3><p>${escape(service.description)}</p>${link('#services','Explore the service →','text-link')}</article>`).join('')}</div>`;
  }
  function baseHome() {
    return `<section class="hero"><div class="hero-copy"><p class="eyebrow">${escape(c.descriptor)}</p><h1>${escape(c.headline)}</h1><p class="intro">${escape(c.introduction)}</p><div class="actions">${link(restaurant ? '#menu' : '#contact',restaurant ? 'Find your next favorite' : 'Tell us about your project')}${link(restaurant ? '#visit' : '#gallery',restaurant ? 'Plan your visit →' : 'Explore our work →','text-link')}</div><p class="hero-footnote">${escape(restaurant ? c.address : c.serviceArea)}</p></div><div class="hero-image">${image(c.heroImage,c.heroAlt,'fetchpriority="high"')}<div class="image-caption">${escape(c.tagline)}</div></div></section>${restaurant ? `<section class="section split"><div>${image(c.foodImage,'Illustrative fresh food served in a bowl','class="feature-image" loading="lazy"')}</div><div><p class="eyebrow">SOMETHING FOR THE WHOLE TABLE</p><h2>A little comfort.<br>A little discovery.</h2><p>Browse the menu, make a plan, and bring someone you love sharing a meal with.</p>${link('#menu','Take a look at the menu →','text-link')}<p class="fine-print">Demo dishes and prices are illustrative. Replace with your actual menu.</p></div></section><section class="highlight"><p class="eyebrow">MAKE YOURSELF AT HOME</p><h2>There’s a place for you here.</h2><p>Find our hours, location, and the details for your next visit.</p>${link('#visit','Hours & location')}</section>` : `<section class="section"><div class="section-title"><div><p class="eyebrow">WHAT WE CAN HELP WITH</p><h2>Good spaces start<br>with a clear plan.</h2></div>${link('#services','All services →','text-link')}</div>${serviceCards()}</section><section class="section work-section"><div class="section-title"><div><p class="eyebrow">THE POSSIBILITIES</p><h2>Room for inspiration.</h2></div>${link('#gallery','Explore the gallery →','text-link')}</div>${c.demo ? '<p class="fine-print">Inspiration photography. These are not completed projects by this fictional business.</p>' : ''}${projectCards(c.projects.slice(0,2))}</section><section class="highlight"><p class="eyebrow">START WITH A CONVERSATION</p><h2>What would you change<br>about your home?</h2><p>Share your ideas, priorities, and timeline. Take the next step with a clear scope.</p>${link('#contact','Start a project conversation')}</section>`}`;
  }
  function menuNotice() {
    return menuState === 'loading' ? 'Loading the latest menu…' : menuState === 'error' ? 'Our menu is temporarily unavailable. Please contact the restaurant for current dishes and prices.' : '';
  }
  function previewDishes() {
    const notice = menuNotice();
    if (notice) return '<p class="empty-state" role="status">'+escape(notice)+'</p>';
    return c.menu.length ? c.menu.slice(0,3).map(item=>'<article>'+(item.image?image(item.image,item.name,'class="menu-preview-photo" loading="lazy"'):'')+'<h3>'+escape(item.name)+'</h3><p>'+escape(item.description)+'</p><strong>'+escape(item.price)+'</strong></article>').join('') : '<p>No dishes are currently listed. Please contact the restaurant.</p>';
  }
  function home() {
    const standard = baseHome();
    const chosen = c.layout || 'showcase';
    const homeImage = image(restaurant && chosen === 'food' ? c.foodImage : c.heroImage, restaurant && chosen === 'food' ? 'Illustrative fresh food' : c.heroAlt, 'fetchpriority="high"');
    const primary = link(restaurant ? '#menu' : '#contact', restaurant ? 'Explore the menu' : 'Plan your project');
    const secondary = link(restaurant ? '#visit' : '#gallery', restaurant ? 'Hours & location →' : 'See our work →', 'text-link');
    const copy = '<div class="hero-copy"><p class="eyebrow">'+escape(c.descriptor)+'</p><h1>'+escape(c.headline)+'</h1><p class="intro">'+escape(c.introduction)+'</p><div class="actions">'+primary+secondary+'</div><p class="hero-footnote">'+escape(c.serviceArea || c.address)+'</p></div>';
    if(chosen === 'showcase') return standard;
    if(chosen === 'premium') return '<section class="hero editorial-hero"><div class="editorial-top">'+copy+'<p class="intro">'+escape(c.tagline)+'</p></div><div class="hero-image">'+homeImage+'</div></section><section class="section editorial-gallery"><p class="eyebrow">SPACES WITH A STORY</p><h2>Considered from every angle.</h2><p class="fine-print">'+(c.demo?'Inspiration photography, not completed client work.':'Explore our featured work.')+'</p>'+projectCards(c.projects.slice(0,2))+'</section><section class="section"><p class="eyebrow">OUR EXPERTISE</p><h2>From vision to the details.</h2>'+serviceCards()+'</section><section class="highlight"><h2>Let’s create something lasting.</h2>'+link('#contact','Start a conversation')+'</section>';
    if(chosen === 'local' && !restaurant) return '<section class="hero compact-hero">'+copy+'<aside class="quick-panel"><p class="eyebrow">WHAT CAN WE HELP WITH?</p><h2>Local help.<br>A clear next step.</h2><div class="quick-links">'+c.services.map(s=>link('#services',s.title+' →','')).join('')+'</div>'+link('#contact','Request an estimate')+'<p class="fine-print">'+escape(c.serviceArea)+'</p></aside></section><div class="local-strip"><p>Services explained clearly</p><p>Your priorities come first</p><p>One place to start a project</p></div><section class="section local-summary"><div><p class="eyebrow">SERVICES FOR YOUR HOME</p>'+serviceCards()+'</div><aside><h2>How can we help?</h2><p>Tell us about the job, where you are, and when you’d like to begin.</p>'+link('#contact','Get in touch →','text-link')+'</aside></section><section class="section"><div class="section-title"><h2>Ideas for your space.</h2>'+link('#gallery','View gallery →','text-link')+'</div>'+projectCards(c.projects.slice(0,2))+'</section>';
    if(chosen === 'food') return '<section class="hero food-hero">'+copy+'<div class="hero-image">'+homeImage+'</div></section><section class="section"><p class="eyebrow">'+(c.demo?'FROM OUR EXAMPLE MENU':'FROM OUR MENU')+'</p><h2>Made for your kind of hungry.</h2><div class="menu-preview">'+previewDishes()+'</div><p class="fine-print">'+(c.demo?'Illustrative dishes and prices. No orders accepted.':'Ask us about ingredients and availability.')+'</p>'+link('#menu','Browse the full menu →','text-link')+'</section><section class="highlight"><h2>A good meal. A great excuse to gather.</h2>'+link('#contact','Catering & inquiries')+'</section>';
    if(chosen === 'local' && restaurant) return '<section class="hero compact-hero">'+copy+'<aside class="quick-panel"><p class="eyebrow">PLAN YOUR NEXT VISIT</p><h2>Good food.<br>Right around the corner.</h2><p>'+escape(c.address)+'</p><div class="quick-links">'+link('#menu','View our menu →','')+link('#visit','Hours & directions →','')+link('#contact','Ask about catering →','')+'</div>'+external(c.orderingUrl,'Order online')+'<p class="fine-print">'+(c.demo?'Demo restaurant · sample address and hours.':'We look forward to seeing you.')+'</p></aside></section><section class="section local-summary"><div><p class="eyebrow">THE EVERYDAY FAVORITES</p><h2>Find something you love.</h2><div class="menu-preview">'+previewDishes()+'</div>'+link('#menu','Full menu →','text-link')+'</div><aside class="visit-card"><h2>Our hours</h2><dl class="hours">'+c.hours.map(([day,time])=>'<div><dt>'+escape(day)+'</dt><dd>'+escape(time)+'</dd></div>').join('')+'</dl>'+link('#visit','Plan your visit →','text-link')+'</aside></section>';
    if(chosen === 'dining') return '<section class="hero hero-full"><div class="hero-background">'+homeImage+'</div>'+copy+'</section><section class="section dining-story"><p class="eyebrow">MORE THAN A MEAL</p><h2>The evening is yours.</h2><p>'+escape(c.about)+'</p>'+link('#about','Meet the people behind the table →','text-link')+'</section><section class="section split"><div>'+image(c.foodImage,'Illustrative restaurant dish','class="feature-image" loading="lazy"')+'</div><div><p class="eyebrow">TAKE YOUR TIME</p><h2>Something worth<br>sitting down for.</h2><p>Discover the menu, plan an occasion, and settle in.</p>'+link('#menu','Explore the menu →','text-link')+'</div></section><section class="highlight"><h2>Make an evening of it.</h2>'+link('#visit','Visit & reservations')+'</section>';
    return standard;
  }
  function services() {
    return `${heading('SERVICES','Built around the way you live.','A clear scope makes it easier to plan the work, compare options, and understand what comes next.')}<div class="service-detail-list">${c.services.map((service,i) => `<section class="service-detail"><span class="number">0${i+1}</span><div><h2>${escape(service.title)}</h2><p class="intro">${escape(service.description)}</p><p>${escape(service.details)}</p>${link('#contact','Discuss this service →','text-link')}</div></section>`).join('')}</div><section class="section process"><p class="eyebrow">HOW A PROJECT TAKES SHAPE</p><h2>Know the next step.</h2><ol>${c.process.map(step=>`<li>${escape(step)}</li>`).join('')}</ol></section>`;
  }
  function gallery() {
    const categories = ['All', ...new Set(c.projects.map(item=>item.category))];
    return `${heading('OUR WORK','A closer look.','Explore the styles and spaces that could shape your next project.')}${c.demo ? '<p class="notice">All images are illustrative inspiration. No portfolio claims are made for this fictional business.</p>' : ''}<div class="filter-bar" role="group" aria-label="Filter projects">${categories.map((category,i)=>`<button type="button" data-project-filter="${escape(category)}" aria-pressed="${i===0}">${escape(category)}</button>`).join('')}</div><div id="project-results" aria-live="polite">${projectCards(c.projects)}</div>`;
  }
  function menu() {
    const categories = ['All', ...new Set(c.menu.map(item=>item.category))];
    return `${heading('THE MENU','Find your next favorite.','Something to start. Something to share. Something just for you.')}<p class="notice">${c.demo ? 'Demonstration menu and prices. No orders are accepted.' : 'Please ask our team about ingredients and dietary requirements before ordering.'}</p><div class="menu-tools"><label>Search the menu<input type="search" id="menu-search" placeholder="Try soup, chicken, or lemonade"></label><label class="checkbox"><input type="checkbox" id="vegetarian"> Show vegetarian options</label></div><div class="filter-bar" role="group" aria-label="Menu categories">${categories.map((category,i)=>`<button type="button" data-menu-filter="${escape(category)}" aria-pressed="${i===0}">${escape(category)}</button>`).join('')}</div><div id="menu-results" aria-live="polite"></div><div class="menu-bottom"><p>For a gathering or a special occasion?</p>${link('#contact','Ask about catering →','text-link')}${external(c.orderingUrl,'Order online')}</div>`;
  }
  function renderMenu(category = 'All') {
    if (menuNotice()) { document.getElementById('menu-results').innerHTML = '<p class="empty-state" role="status">'+escape(menuNotice())+'</p>'; return; }
    const query = document.getElementById('menu-search').value.trim().toLowerCase();
    const vegetarian = document.getElementById('vegetarian').checked;
    const items = c.menu.filter(item=>(category==='All'||item.category===category)&&(!vegetarian||item.tags.includes('Vegetarian'))&&`${item.name} ${item.description}`.toLowerCase().includes(query));
    const categories = [...new Set(items.map(item=>item.category))];
    document.getElementById('menu-results').innerHTML = items.length ? categories.map(category=>`<section class="menu-category"><h2>${escape(category)}</h2><div class="menu-grid">${items.filter(item=>item.category===category).map(item=>`<article class="menu-item${item.image ? ' has-photo' : ''}">${item.image ? image(item.image,item.name,'class="menu-dish-photo" loading="lazy"') : ''}<div><h3>${escape(item.name)}</h3><p>${escape(item.description)}</p>${item.tags.length ? `<span class="diet-label">${escape(item.tags.join(' · '))}</span>` : ''}</div><strong>${escape(item.price)}</strong></article>`).join('')}</div></section>`).join('') : '<p class="empty-state">No dishes match your search. Try another search or category.</p>';
  }
  function about() {
    return `${heading(restaurant ? 'OUR STORY' : 'ABOUT US',restaurant ? 'A table worth coming back to.' : 'Good work starts with good people.')}<section class="split about-content"><div>${image(c.heroImage,c.heroAlt,'class="feature-image" loading="lazy"')}</div><div><p class="intro">${escape(c.about)}</p><h2>${escape(c.tagline)}</h2><p>${restaurant ? 'Use this space to introduce the owners, kitchen team, food traditions, and the neighborhood you serve.' : 'Use this space to explain how you communicate, plan projects, and help customers understand their options. Publish only verified credentials and authentic customer feedback.'}</p>${link(restaurant ? '#visit' : '#contact',restaurant ? 'Come visit →' : 'Let’s talk about your project →','text-link')}</div></section>`;
  }
  function visit() {
    return `${heading('COME ON OVER','We’ll save you a place.','A good meal starts with a simple plan.')}<section class="split visit-content"><div class="visit-card"><h2>Hours at the table</h2><dl class="hours">${c.hours.map(([day,time])=>`<div><dt>${escape(day)}</dt><dd>${escape(time)}</dd></div>`).join('')}</dl>${c.demo ? '<p class="fine-print">Example hours for a fictional restaurant.</p>' : ''}</div><div><p class="eyebrow">FIND US</p><h2>${escape(c.name)}</h2><p class="intro">${escape(c.address)}</p>${c.demo ? '<p class="notice">Sample address for this fictional restaurant.</p>' : ''}<div class="actions">${external(c.mapUrl,'Get directions')}${external(c.reservationUrl,'Reserve a table')}${external(c.orderingUrl,'Order online')}</div>${!url(c.reservationUrl) ? '<p>For reservation information, use the inquiry page or your restaurant’s published contact details.</p>' : ''}${link('#contact','Contact the restaurant →','text-link')}</div></section>`;
  }
  function contact() {
    const myhomebro = c.myhomebro || {};
    return `${heading(restaurant ? 'GATHER AROUND' : 'LET’S MAKE A PLAN',restaurant ? 'A little more room at the table.' : 'Tell us what you have in mind.',restaurant ? 'Planning a gathering? Start with the date, guest count, and the kind of meal you have in mind.' : 'Share the space, the change you want, and what matters most to you.')}<section class="contact-layout"><div><h2>${restaurant ? 'Catering & inquiries' : 'Your next project starts here.'}</h2><p>${escape(restaurant ? c.catering : 'A few details help prepare a useful first conversation. An inquiry does not create a contract or reserve a project date.')}</p><p class="contact-area">${escape(restaurant ? c.address : c.serviceArea)}</p>${c.demo ? '<div class="notice"><strong>Try the demo form.</strong><p>Use fictional details. Your brief stays on this page; it is not sent or saved to a server.</p></div>' : ''}${!restaurant ? `<div class="platform-box"><h3>Keep the project organized</h3><p>${c.demo ? 'This template can connect customers to the contractor’s own MyHomeBro project link and referral program.' : 'Use our project platform links to take the next step.'}</p>${external(myhomebro.projectUrl,'Start a project with us')}${external(myhomebro.referralUrl,'Explore MyHomeBro','text-link')}${url(myhomebro.qrImage) ? image(myhomebro.qrImage,'Scan this contractor’s MyHomeBro referral QR code','class="referral-qr"') : ''}${c.demo ? '<p class="fine-print">Customer-specific project links and referral QR codes are configured before launch. No demo referral is attributed.</p>' : ''}</div>` : ''}</div><form id="inquiry-form"><label>Your name<input name="name" required maxlength="100" autocomplete="name"></label><label>Email address<input name="email" required type="email" maxlength="160" autocomplete="email"></label>${restaurant ? '<div class="fields"><label>Event date (optional)<input name="date" type="date"></label><label>Guests (optional)<input name="guests" type="number" min="1" max="10000"></label></div>' : '<label>Service<select name="service">'+c.services.map(service=>`<option>${escape(service.title)}</option>`).join('')+'<option>Something else</option></select></label><label>City / project area<input name="area" maxlength="160"></label>'}<label>${restaurant ? 'Tell us about your gathering' : 'Tell us about the project'}<textarea name="details" rows="5" required maxlength="1500"></textarea></label><p class="fine-print">${c.demo ? 'Demo only. Nothing is submitted.' : 'Review your inquiry before sending it through your email app. No automatic submission.'}</p><button class="button" type="submit">${c.demo ? 'Preview my demo brief' : 'Review my inquiry'} →</button><div id="inquiry-result" tabindex="-1" aria-live="polite"></div></form></section>`;
  }
  function bind(page) {
    const toggle = document.querySelector('.nav-toggle');
    toggle.addEventListener('click',()=>{const open=toggle.getAttribute('aria-expanded')!=='true';toggle.setAttribute('aria-expanded',String(open));document.getElementById('navigation').classList.toggle('open',open);});
    if(page==='gallery') document.querySelectorAll('[data-project-filter]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('[data-project-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));document.getElementById('project-results').innerHTML=projectCards(c.projects.filter(item=>button.dataset.projectFilter==='All'||item.category===button.dataset.projectFilter));}));
    if(page==='menu') {let category='All';renderMenu();document.getElementById('menu-search').addEventListener('input',()=>renderMenu(category));document.getElementById('vegetarian').addEventListener('change',()=>renderMenu(category));document.querySelectorAll('[data-menu-filter]').forEach(button=>button.addEventListener('click',()=>{category=button.dataset.menuFilter;document.querySelectorAll('[data-menu-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===button)));renderMenu(category);}));}
    const form=document.getElementById('inquiry-form');
    if(form) form.addEventListener('submit',event=>{
      event.preventDefault(); const data=new FormData(form); const brief=[`${c.name} — ${restaurant?'Catering inquiry':'Project inquiry'}`,...Array.from(data.entries()).map(([key,value])=>`${key}: ${value}`)].join('\n');
      const result=document.getElementById('inquiry-result'); result.replaceChildren(); const title=document.createElement('h3'); title.textContent=c.demo?'Your demo brief':'Review your inquiry'; const pre=document.createElement('pre'); pre.textContent=brief;result.append(title,pre);
      if(!c.demo && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(c.email || '')) {const action=document.createElement('a');action.className='button';action.href=`mailto:${c.email}?subject=${encodeURIComponent(restaurant?'Catering inquiry':'Project inquiry')}&body=${encodeURIComponent(brief)}`;action.textContent='Open email to send ↗';result.append(action);}
      const note=document.createElement('p');note.textContent=c.demo?'Demo preview only. No inquiry was sent.':c.email?'Send the email from your email app to deliver this inquiry.':'Email delivery is not configured. Contact the business using its published details.';result.append(note);result.focus();
    });
  }
  let firstRender = true;
  function render() {
    const requested=location.hash.slice(1)||'home';
    // #main is an accessible in-page skip target, not a page change.
    if(requested==='main' && document.getElementById('main')) {document.getElementById('main').focus();return;}
    const page=pages.some(([id])=>id===requested)?requested:'home';
    const content={home,services,gallery,menu,about,visit,contact}[page]();
    root.innerHTML=`${header(page)}<main id="main" tabindex="-1" class="${page==='home'?'home-page':'inner-page'}">${content}</main>${footer()}`;
    document.title=`${c.name} | ${pages.find(([id])=>id===page)[1]}${c.demo?' — Website Demo':''}`;
    bind(page);window.scrollTo(0,0);if(!firstRender)document.getElementById('main').focus({preventScroll:true});firstRender=false;
  }
  async function loadConnectedMenu() {
    if (!restaurant || !c.menuFeedUrl) return;
    const controller = new AbortController();
    const timeout = setTimeout(()=>controller.abort(), 10000);
    try {
      const feed = new URL(c.menuFeedUrl);
      const allowedHosts = c.stagingMenuPreview === true ? ['myhomebro.pythonanywhere.com'] : ['www.myhomebro.com', 'myhomebro.com'];
      if (feed.protocol !== 'https:' || !allowedHosts.includes(feed.hostname) || !/^\/api\/projects\/public\/restaurant-menus\/[0-9a-f-]{36}\/$/i.test(feed.pathname) || feed.search || feed.hash || feed.username || feed.password || feed.port) throw new Error('Invalid menu connection');
      const response = await fetch(feed.href, {credentials:'omit', cache:'no-store', redirect:'error', signal:controller.signal});
      if (!response.ok) throw new Error('Menu unavailable');
      const data = await response.json();
      if (data.currency !== 'USD' || !Array.isArray(data.items) || data.items.length > 150) throw new Error('Invalid menu');
      c.menu = data.items.map(item=>{
        if (typeof item.name !== 'string' || typeof item.description !== 'string' || typeof item.category !== 'string' || !/^\d{1,6}\.\d{2}$/.test(String(item.price))) throw new Error('Invalid dish');
        let photo = '';
        if (item.photo_url) {
          const parsed = new URL(item.photo_url);
          if (parsed.origin !== feed.origin || !parsed.pathname.startsWith(feed.pathname+'photos/')) throw new Error('Invalid photo');
          photo = parsed.href;
        }
        return {name:item.name,description:item.description,category:item.category,price:new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(item.price)),tags:item.vegetarian?['Vegetarian']:[],image:photo};
      });
      menuState = 'ready';
    } catch {
      c.menu = [];
      menuState = 'error';
    } finally {
      clearTimeout(timeout);
      render();
    }
  }
  window.addEventListener('hashchange',render);render();loadConnectedMenu();
})();
