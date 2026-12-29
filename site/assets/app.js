(() => {
  const DATA = [];
  for (const gift of (window.ADVENT || [])) DATA[gift.day - 1] = gift;
  const KEY = 'ai-sheep-advent-v1';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  let opened = new Set();
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || '[]');
    if (Array.isArray(saved)) {
      for (let i = 1; i <= 10; i++) if (saved.includes(i)) opened.add(i);
    }
  } catch (_) {}

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify([...opened])); } catch (_) {}
  }
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  // Координаты иконок подарков на изображении 682×1024.
  const cols = [[42,162],[168,283],[288,400],[405,520],[524,643]];
  const rows = [[490,632],[648,786]];
  const gifts = $('#gifts');
  gifts.innerHTML = rows.flatMap(([y0,y1], r) => cols.map(([x0,x1], c) => {
    const n = r * 5 + c + 1;
    const title = DATA[n-1]?.short || '';
    const edge = c === 0 ? ' edge-left' : c === 4 ? ' edge-right' : '';
    return `<a class="gift-icon${edge}" href="#day-${n}" data-day="${n}" aria-label="Подарок ${n}: ${esc(title)}"
      style="left:${x0/682*100}%;top:${y0/1024*100}%;width:${(x1-x0)/682*100}%;height:${(y1-y0)/1024*100}%">
      <span class="gift-glow" aria-hidden="true"></span>
      <span class="gift-tip" aria-hidden="true">${esc(title)}</span>
    </a>`;
  })).join('');

  $('#desk-gifts').innerHTML = Array.from({length: 10}, (_, i) => {
    const n = i + 1;
    const title = DATA[i]?.short || '';
    const edge = i % 5 === 0 ? ' edge-left' : i % 5 === 4 ? ' edge-right' : '';
    return `<a class="desk-gift${edge}" href="#day-${n}" data-day="${n}" aria-label="Подарок ${n}: ${esc(title)}">
      <span class="desk-box" aria-hidden="true" style="background-position:${i % 5 * 25}% ${i < 5 ? 0 : 100}%"></span>
      <span class="gift-tip" aria-hidden="true">${esc(title)}</span>
    </a>`;
  }).join('');

  let toastTimer;
  function toast(msg) {
    const t = $('#toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
  }

  function size(bytes) {
    if (bytes < 1024) return bytes + ' Б';
    if (bytes < 1024*1024) return Math.max(1, Math.round(bytes/1024)) + ' КБ';
    return (bytes/1024/1024).toFixed(1) + ' МБ';
  }

  const BRAND = {notion:'#111',github:'#181717',claude:'#d97757',cursor:'#111',n8n:'#ea4b71',python:'#3776ab',openai:'#111',telegram:'#26a5e4',playwright:'#2ead33',docker:'#2496ed',figma:'#f24e1e'};
  const LINE = {
    download:'<path d="M12 3v12m-5-5 5 5 5-5M4 20h16"/>',
    bug:'<rect x="7" y="7" width="10" height="13" rx="5"/><path d="M9 7a3 3 0 0 1 6 0M3 12h4m10 0h4M4 6l3 3m13 0 3-3M4 19l3-3m10 0 3 3"/>',
    coin:'<circle cx="12" cy="12" r="9"/><path d="M14.5 9a3 3 0 0 0-5 1.5c0 2 5 1.5 5 3.5a3 3 0 0 1-5 1.5M12 6v12"/>',
    chat:'<path d="M4 5h16v11H9l-5 4z"/>',
    chart:'<path d="M4 20V10m6 10V4m6 16v-7m4 7H3"/>',
    book:'<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zm0 16V5m4 2h7"/>',
    file:'<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6m-6 4h6"/>',
    check:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    layers:'<path d="m12 3 9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5"/>',
    play:'<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/>',
    star:'<path d="m12 3 2.8 5.8 6.2.9-4.5 4.4 1 6.2L12 17.4l-5.5 2.9 1-6.2L3 9.7l6.2-.9z"/>',
    shield:'<path d="M12 3 4 6v6c0 5 4 8 8 9 4-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    search:'<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    rocket:'<path d="M14 4c3-1 5-1 6-1 0 1 0 3-1 6l-7 7-5-5zM7 11H3l3-4h5m2 9v4l4-3v-5M6 16l-3 5 5-3"/><circle cx="15" cy="8" r="1.5"/>',
    gift:'<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M5 12v9h14v-9M12 8v13M12 8C10 4 6 4 7 7c.5 1 3 1 5 1zm0 0c2-4 6-4 5-1-.5 1-3 1-5 1z"/>'
  };
  const LINE_COLOR = {download:'#2f6fe0',bug:'#d23b3b',coin:'#e0a21b',chat:'#7b4be0',chart:'#1f9d6b',book:'#2f6fe0',file:'#e07a1f',check:'#1f9d6b',layers:'#7b4be0',play:'#d23b3b',star:'#e0a21b',shield:'#1f9d6b',search:'#2f6fe0',rocket:'#e05a2b',gift:'#c4161f'};
  function icon(name) {
    if (name === 'drive') return '<svg viewBox="0 0 87.3 78" aria-hidden="true"><path fill="#0066da" d="m6.6 66.85 3.85 6.65c.8 1.4 1.95 2.5 3.3 3.3l13.75-23.8h-27.5c0 1.55.4 3.1 1.2 4.5z"/><path fill="#00ac47" d="m43.65 25-13.75-23.8c-1.35.8-2.5 1.9-3.3 3.3l-25.4 44a9.06 9.06 0 0 0-1.2 4.5h27.5z"/><path fill="#ea4335" d="m73.55 76.8c1.35-.8 2.5-1.9 3.3-3.3l1.6-2.75 7.65-13.25c.8-1.4 1.2-2.95 1.2-4.5h-27.502z"/><path fill="#00832d" d="m43.65 25 13.75-23.8c-1.35-.8-2.9-1.2-4.5-1.2h-18.5c-1.6 0-3.15.45-4.5 1.2z"/><path fill="#2684fc" d="m59.8 53h-32.3l-13.75 23.8c1.35.8 2.9 1.2 4.5 1.2h50.8c1.6 0 3.15-.45 4.5-1.2z"/><path fill="#ffba00" d="m73.4 26.5-12.7-22c-.8-1.4-1.95-2.5-3.3-3.3l-13.75 23.8 16.15 28h27.45c0-1.55-.4-3.1-1.2-4.5z"/></svg>';
    if (name === 'apify') return '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#97d700" d="M2 3h8L4 19z"/><path fill="#20a2f3" d="M14 3h8l-1 14z"/><path fill="#ff9012" d="m12 6 7 13-13 3z"/></svg>';
    const path = window.ADVENT_ICONS[name];
    if (path) return `<svg viewBox="0 0 24 24" fill="${BRAND[name] || '#111'}" aria-hidden="true"><path d="${path}"/></svg>`;
    return `<svg viewBox="0 0 24 24" fill="none" stroke="${LINE_COLOR[name] || 'currentColor'}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${LINE[name]}</svg>`;
  }

  function fitTitle() {
    const h1 = $('.hero-intro h1');
    if (!h1 || !h1.clientWidth) return;
    h1.style.fontSize = '';
    const probe = document.createElement('span');
    probe.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap';
    h1.appendChild(probe);
    let widest = 0;
    for (const word of h1.firstChild.textContent.split(/[ \t\n]+/)) {
      for (const part of word.match(/[^-]+-?|-/g) || []) {
        probe.textContent = part;
        widest = Math.max(widest, probe.getBoundingClientRect().width);
      }
    }
    probe.remove();
    const room = h1.clientWidth;
    if (widest > room) {
      const size = parseFloat(getComputedStyle(h1).fontSize);
      h1.style.fontSize = Math.floor(size * room / widest * 0.98 * 10) / 10 + 'px';
    }
  }
  window.addEventListener('resize', fitTitle);
  if (document.fonts) {
    document.fonts.ready.then(fitTitle);
    document.fonts.addEventListener('loadingdone', fitTitle);
  }

  // Keep short words and numbers on the same line as the word that follows.
  const glue = s => esc(s).replace(/(\S+) /g, (all, w) => /^([а-яёa-z]{1,2}|\d+)$/i.test(w) ? w + '\u00a0' : all);

  function renderGift(n) {
    const g = DATA[n-1];
    const h = window.ADVENT_HERO[n-1];
    const main = $('#gift-main');
    let done = false;
    try { done = localStorage.getItem(KEY+'-done-'+n) === '1'; } catch(_){}
    const videos = (g.videos || []).map(v => `<figure class="video"><video controls preload="metadata" playsinline ${v.poster ? `poster="${esc(v.poster)}"` : ''} src="${esc(v.href)}"></video><figcaption>${esc(v.label)}</figcaption></figure>`).join('');
    const num = String(n).padStart(2,'0');
    main.innerHTML = `
      <section class="hero">
        <div class="hero-sky" aria-hidden="true"></div>
        <img class="hero-tree hero-tree-r" src="assets/inner/tree.webp" alt="" aria-hidden="true">
        <header class="hero-top">
          <a class="back" href="#calendar" aria-label="К календарю"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg></a>
          <a class="hero-brand" href="#calendar">AI ADVENT CALENDAR</a>
          <span class="hero-greet" aria-hidden="true">С Новым годом! ♡</span>
        </header>

        <div class="hero-grid">
          <div class="hero-intro">
            <div class="day-badge" role="img" aria-label="День ${num}">
              <img src="assets/inner/badge.webp" alt="">
              <span>${num}</span>
            </div>
            <h1>${glue(h.title)}</h1>
            <p class="hero-lead">${glue(h.lead)}</p>
          </div>
          <img class="hero-goat" src="assets/inner/goat.webp" alt="Козочка в красном шарфе держит подарок" width="341" height="457">

          <div class="inside">
            <h2>Что внутри:</h2>
            <ul>
              ${h.items.map(([ic,t,d]) => `<li><span class="inside-icon">${icon(ic)}</span><span><b>${esc(t)}</b><small>${esc(d)}</small></span></li>`).join('')}
            </ul>
          </div>

          <div class="laptop" aria-hidden="true">
            <div class="laptop-screen">
              <svg class="laptop-lines" viewBox="0 0 300 180" preserveAspectRatio="none"><path d="M150 52V90M150 90C150 112 70 100 70 128M150 90C150 112 230 100 230 128"/></svg>
              <span class="node node-top">${icon(h.items[0][0])}</span>
              <span class="node node-left">${icon(h.items[1][0])}</span>
              <span class="node node-right">${icon(h.items[2][0])}</span>
              <span class="hub">${esc(h.hub)}</span>
            </div>
            <div class="laptop-base"></div>
          </div>

          <div class="task">
            <span class="task-icon">${icon('gift')}</span>
            <div><h2>Практическое задание:</h2><p>${esc(h.task)}</p></div>
          </div>
          <p class="hero-note">${esc(h.note)} <span aria-hidden="true">♡</span></p>

          <div class="hero-actions">
            <a class="take" href="${esc(g.zip.href)}" download">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11m-5-5 5 5 5-5M5 20h14"/></svg>
              Забрать подарок
            </a>
            <div class="hero-links">
              <a href="${esc(g.pdf.href)}" download>PDF-инструкция</a>
              <a href="#day-${n}" data-scroll="sec-1">Читать инструкцию ↓</a>
            </div>
          </div>
        </div>
      </section>

      <div class="gift-body">
        <div class="gift-layout">
          <aside class="toc">
            <p class="eyebrow">СОДЕРЖАНИЕ</p>
            ${g.sections.map(s=>`<a href="#day-${n}" data-scroll="sec-${s.id}">${esc(s.title)}</a>`).join('')}
            <a href="#day-${n}" data-scroll="downloads">Скачать материалы</a>
          </aside>
          <article class="content">
            <header class="content-head">
              <p class="eyebrow">ДЕНЬ ${num} / 10 · ${esc(g.time)}</p>
              <h2>${esc(g.title)}</h2>
              <p>${esc(g.summary)}</p>
            </header>
            ${g.sections.map((s,i)=>`<section class="content-section" id="sec-${s.id}"><div class="section-index">0${i+1}</div><h2>${esc(s.title)}</h2>${s.html}</section>`).join('')}
            ${videos ? `<section class="content-section"><h2>Видеоинструкция</h2><div class="videos">${videos}</div></section>` : ''}
            <section class="content-section" id="downloads">
              <h2>Скачать материалы</h2>
              <div class="downloads">
                ${[g.zip,g.pdf,...g.files].map(f=>`<a class="download" href="${esc(f.href)}" download><span class="ext">${esc(f.ext)}</span><span class="dl-name">${esc(f.label)}</span><span class="dl-size">${size(f.size)}</span><span aria-hidden="true">↓</span></a>`).join('')}
              </div>
            </section>
            <label class="done"><input type="checkbox" id="done" ${done?'checked':''}><span>Я выполнил(а) практическое задание</span></label>
            <div class="gift-nav">
              <a class="btn btn-ghost" href="#calendar">← К календарю</a>
              ${n<10 ? `<button type="button" class="btn btn-gold" id="gift-next">${opened.has(n+1)?'Перейти к дню':'Открыть день'} ${n+1} →</button>` : `<a class="btn btn-gold" href="#calendar">Вернуться к календарю</a>`}
            </div>
          </article>
        </div>
      </div>`;
    $$('[data-scroll]', main).forEach(a => a.addEventListener('click', e => {
      e.preventDefault();
      document.getElementById(a.dataset.scroll)?.scrollIntoView({behavior: reduced?'auto':'smooth', block:'start'});
    }));
    $$('.content pre', main).forEach(pre => {
      const wrap = document.createElement('div');
      wrap.className = 'code-wrap';
      pre.parentNode.insertBefore(wrap, pre);
      wrap.appendChild(pre);
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'copy'; b.textContent = 'Копировать';
      b.addEventListener('click', async () => {
        const text = pre.innerText;
        let copied = false;
        const ta = document.createElement('textarea');
        ta.value=text;
        ta.style.cssText='position:fixed;left:-9999px;top:0';
        document.body.appendChild(ta);
        ta.select();
        try { copied=document.execCommand('copy'); } catch(_) {}
        ta.remove();
        b.focus({preventScroll:true});
        if (!copied) {
          try {
            if (navigator.clipboard && window.isSecureContext) {
              await navigator.clipboard.writeText(text);
              copied=true;
            }
          } catch(_) {}
        }
        if (!copied) {
          const range=document.createRange();
          range.selectNodeContents(pre);
          const selection=window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
          toast('Текст выделен. Скопируйте его сочетанием клавиш или через меню устройства.');
        }
        b.textContent=copied?'Скопировано':'Текст выделен';
        setTimeout(()=>b.textContent='Копировать',1600);
      });
      wrap.appendChild(b);
    });
    $$('.content table', main).forEach(t => {
      const w=document.createElement('div'); w.className='table-wrap'; t.parentNode.insertBefore(w,t); w.appendChild(t);
      const heads = $$('thead th', t).map(th => th.textContent.trim());
      if (heads.length > 2) {
        t.classList.add('stack');
        $$('tbody tr', t).forEach(tr => [...tr.children].forEach((td, i) => { td.dataset.label = heads[i] || ''; }));
      }
    });
    $('#done').addEventListener('change', e => {
      try { localStorage.setItem(KEY+'-done-'+n, e.target.checked?'1':'0'); } catch(_){}
    });
    const next = $('#gift-next');
    if (next) next.addEventListener('click', () => { location.hash = '#day-' + (n+1); });
    document.title = `День ${n}. ${g.short} — AI ADVENT CALENDAR`;
  }

  function route() {
    const h = location.hash;
    let view = 'calendar';
    const m = h.match(/^#day-(\d+)$/);
    if (m) {
      const n = Number(m[1]);
      if (n >= 1 && n <= 10 && DATA[n-1]) {
        opened.add(n); save();
        view='gift'; renderGift(n);
      } else {
        history.replaceState(null,'','#calendar');
      }
    }
    if (view !== 'gift') {
      $$('video').forEach(v => v.pause());
      $('#gift-main').innerHTML = '';
      document.title = 'AI ADVENT CALENDAR — 10 подарков';
    }
    for (const id of ['calendar','gift']) $('#'+id).hidden = id !== view;
    document.body.dataset.view = view;
    if (view === 'gift') fitTitle();
    window.scrollTo({top:0, behavior:'instant'});
  }
  window.addEventListener('hashchange', route);

  const snow = $('#snow');
  if (!reduced) {
    for (let i=0;i<50;i++) {
      const p=document.createElement('i');
      const d=2+Math.random()*4;
      p.style.left=Math.random()*100+'%';
      p.style.width=p.style.height=d+'px';
      p.style.opacity=(.3+Math.random()*.5).toFixed(2);
      p.style.animationDuration=(10+Math.random()*14)+'s';
      p.style.animationDelay=(-Math.random()*24)+'s';
      snow.appendChild(p);
    }
  }
  route();
})();
