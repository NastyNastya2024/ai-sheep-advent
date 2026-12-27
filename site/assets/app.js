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
  const available = n => n >= 1 && n <= 10;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  // Расположение и наклон цифр повторяют исходный календарь.
  // [номер, левый край, верх, правый край, низ, x цифры, y цифры, поворот, тон]
  const panels = {
    left: {box:[84,136,162,530], doors:[
      [7,84,136,162,184,53,50,0,'a'],
      [20,84,184,162,214,52,50,0,'b'],
      [9,84,214,162,250,57,50,0,'a'],
      [21,84,250,123,530,50,70,180,'b'],
      [15,123,250,162,530,50,20,-90,'a']
    ]},
    center: {box:[198,140,443,525], doors:[
      [1,198,140,232,325,47,40,0,'a'],
      [16,232,140,276,325,52,40,-90,'c'],
      [12,198,325,276,365,55,48,0,'b'],
      [2,198,365,276,400,50,48,0,'c'],
      [24,198,400,276,525,43,48,0,'a'],
      [18,276,140,326,325,50,13,0,'c'],
      [22,276,325,326,525,50,22,-90,'a'],
      [3,326,140,371,259,50,75,180,'a',true],
      [4,326,259,371,525,50,46,0,'c'],
      [8,371,140,443,187,50,50,0,'a'],
      [6,371,187,443,255,50,50,0,'b'],
      [10,371,255,443,525,50,23,-90,'d']
    ]},
    right: {box:[485,132,563,530], doors:[
      [14,485,132,521,310,50,20,-90,'b'],
      [5,521,132,563,276,50,38,0,'c'],
      [23,521,276,563,309,50,50,0,'b'],
      [13,485,310,521,376,50,43,0,'a'],
      [11,521,309,563,376,50,50,0,'d'],
      [19,485,376,521,530,50,80,180,'c'],
      [17,521,376,563,530,50,20,-90,'b']
    ]}
  };

  const cabinet = $('#cabinet');
  for (const side of ['left','center','right']) {
    const panel = document.createElement('div');
    panel.className = 'wing wing-' + side;
    const inner = document.createElement('div');
    inner.className = 'wing-inner';
    const {box:[bx0,by0,bx1,by1],doors}=panels[side];
    for (const [n,x0,y0,x1,y1,nx,ny,rot,tone,duplicate] of doors) {
      const active = n >= 1 && n <= 10;
      const cell = document.createElement('div');
      cell.className = 'cell' + (active ? ' active' : ' decor') + ' tex-' + tone;
      cell.style.cssText = `left:${(x0-bx0)/(bx1-bx0)*100}%;top:${(y0-by0)/(by1-by0)*100}%;width:${(x1-x0)/(bx1-bx0)*100}%;height:${(y1-y0)/(by1-by0)*100}%;--nx:${nx}%;--ny:${ny}%;--rot:${rot}deg`;
      if (rot === -90) cell.classList.add('vertical');
      if (n >= 10) cell.classList.add('double');
      if (active) {
        cell.innerHTML = `<div class="cell-inside"><span>День ${n}</span><b>${esc(DATA[n-1]?.short || '')}</b></div>
          <button type="button" class="door" data-day="${n}"><span class="num">${n}</span><span class="door-mark" aria-hidden="true"></span></button>`;
      } else {
        cell.innerHTML = `<div class="decor-face" aria-hidden="true"><span class="num">${n}</span></div>`;
      }
      inner.appendChild(cell);
    }
    panel.appendChild(inner);
    cabinet.appendChild(panel);
  }

  let toastTimer;
  function toast(msg) {
    const t = $('#toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
  }

  let busy = false;
  function openDay(n, fromDoor = true) {
    if (busy) return;
    if (!available(n)) {
      const next = [...Array(10)].map((_,i) => i+1).find(i => !opened.has(i));
      toast(`Сначала откройте подарок ${next}. Дверцы открываются по порядку.`);
      const d = $(`.door[data-day="${n}"]`);
      if (d && !reduced) {
        d.classList.remove('shake'); void d.offsetWidth; d.classList.add('shake');
      }
      return;
    }
    const first = !opened.has(n);
    opened.add(n); save();
    if (first && fromDoor && !reduced) {
      busy = true;
      const cell = $(`.door[data-day="${n}"]`).closest('.cell');
      cell.classList.add('opening');
      burst(cell);
      setTimeout(() => { busy = false; location.hash = '#day-' + n; }, 750);
    } else {
      location.hash = '#day-' + n;
    }
  }

  function burst(cell) {
    const r = cell.getBoundingClientRect();
    for (let i = 0; i < 22; i++) {
      const p = document.createElement('i');
      p.className = 'spark';
      p.style.left = (r.left + r.width/2) + 'px';
      p.style.top = (r.top + r.height/2) + 'px';
      const a = Math.random() * Math.PI * 2, dist = 50 + Math.random()*130;
      p.style.setProperty('--dx', Math.cos(a)*dist + 'px');
      p.style.setProperty('--dy', Math.sin(a)*dist - 30 + 'px');
      p.style.setProperty('--rot', Math.random()*360 + 'deg');
      document.body.appendChild(p);
      setTimeout(() => p.remove(), 900);
    }
  }

  cabinet.addEventListener('click', e => {
    const b = e.target.closest('.door');
    if (b) openDay(Number(b.dataset.day));
    else {
      const d = e.target.closest('.decor');
      if (d) toast('Подарки находятся за дверцами с 1 по 10.');
    }
  });

  function renderCalendar() {
    $$('.door', cabinet).forEach(d => {
      const n = Number(d.dataset.day), cell = d.closest('.cell');
      cell.classList.remove('opening');
      cell.classList.toggle('opened', opened.has(n));
      cell.classList.toggle('ready', available(n) && !opened.has(n));
      cell.classList.toggle('locked', !available(n));
      const title = DATA[n-1]?.short || '';
      d.setAttribute('aria-label', `День ${n}: ${opened.has(n) || available(n) ? title : 'закрыто'}${opened.has(n) ? ', открыто' : ''}`);
      d.title = available(n) ? `День ${n}. ${title}` : `День ${n}. Открыть подарок`;
    });
    const count = opened.size;
    $('#progress-text').textContent = `Открыто ${count} из 10`;
    $('#progress').setAttribute('aria-valuenow', count);
    $('#progress span').style.width = count * 10 + '%';
    const next = [...Array(10)].map((_,i)=>i+1).find(i=>!opened.has(i));
    const btn = $('#next-gift');
    btn.textContent = next ? `Открыть подарок ${next}` : 'Вернуться к финальному подарку';
    btn.onclick = () => openDay(next || 10, true);

    $('#gift-list').innerHTML = DATA.filter(Boolean).map(g => {
      const n = g.day;
      return `<button type="button" class="gift-card ${opened.has(n)?'is-open':''} ${available(n)?'':'is-locked'}" data-day="${n}">
        <span class="gc-num">${String(n).padStart(2,'0')}</span>
        <span class="gc-text"><b>${esc(g.short)}</b><small>${opened.has(n)?'Открыто · ' + esc(g.time):available(n)?'Можно открыть · ' + esc(g.time):'Можно открыть · ' + esc(g.time)}</small></span>
        <span class="gc-arrow" aria-hidden="true">${available(n)?'↗':'·'}</span>
      </button>`;
    }).join('');
  }
  $('#gift-list').addEventListener('click', e => {
    const b = e.target.closest('[data-day]');
    if (b) openDay(Number(b.dataset.day), false);
  });
  $('#reset').addEventListener('click', () => {
    if (confirm('Закрыть все подарки и начать календарь заново?')) {
      opened.clear(); save();
      try { for (let i=1;i<=10;i++) localStorage.removeItem(KEY+'-done-'+i); } catch(_){}
      renderCalendar();
    }
  });

  function size(bytes) {
    if (bytes < 1024) return bytes + ' Б';
    if (bytes < 1024*1024) return Math.max(1, Math.round(bytes/1024)) + ' КБ';
    return (bytes/1024/1024).toFixed(1) + ' МБ';
  }

  function renderGift(n) {
    const g = DATA[n-1];
    const main = $('#gift-main');
    let done = false;
    try { done = localStorage.getItem(KEY+'-done-'+n) === '1'; } catch(_){}
    const videos = (g.videos || []).map(v => `<figure class="video"><video controls preload="metadata" playsinline ${v.poster ? `poster="${esc(v.poster)}"` : ''} src="${esc(v.href)}"></video><figcaption>${esc(v.label)}</figcaption></figure>`).join('');
    main.innerHTML = `
      <section class="gift-cover">
        <div class="gift-cover-text">
          <p class="eyebrow">ДЕНЬ ${String(n).padStart(2,'0')} / 10 · ${esc(g.time)}</p>
          <h1>${esc(g.title)}</h1>
          <p>${esc(g.summary)}</p>
          <div class="actions">
            <a class="btn btn-gold" href="${esc(g.zip.href)}" download>Скачать весь набор ZIP</a>
            <a class="btn btn-ghost" href="${esc(g.pdf.href)}" download>PDF-инструкция</a>
          </div>
        </div>
        <div class="gift-cover-art"><img src="assets/cover.jpg" alt=""><span>${n}</span></div>
      </section>
      <div class="gift-layout">
        <aside class="toc">
          <p class="eyebrow">СОДЕРЖАНИЕ</p>
          ${g.sections.map(s=>`<a href="#day-${n}" data-scroll="sec-${s.id}">${esc(s.title)}</a>`).join('')}
          <a href="#day-${n}" data-scroll="downloads">Скачать материалы</a>
        </aside>
        <article class="content">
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
            ${n<10 ? `<button type="button" class="btn btn-gold" id="gift-next">${opened.has(n+1)?'Перейти к дню':'Открыть день'} ${n+1} →</button>` : `<a class="btn btn-gold" href="#calendar">Все подарки открыты</a>`}
          </div>
        </article>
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
    });
    $('#done').addEventListener('change', e => {
      try { localStorage.setItem(KEY+'-done-'+n, e.target.checked?'1':'0'); } catch(_){}
    });
    const next = $('#gift-next');
    if (next) next.addEventListener('click', () => openDay(n+1,false));
    document.title = `День ${n}. ${g.short} — AI SHEEP ADVENT`;
  }

  function route() {
    const h = location.hash || '#cover';
    let view = 'cover';
    const m = h.match(/^#day-(\d+)$/);
    if (m) {
      const n = Number(m[1]);
      if (n >= 1 && n <= 10 && DATA[n-1] && opened.has(n)) {
        view='gift'; renderGift(n);
      } else {
        view='calendar';
        history.replaceState(null,'','#calendar');
        toast('Откройте этот подарок в календаре.');
      }
    } else if (h === '#calendar') view='calendar';
    $$('video').forEach(v => { if(view!=='gift') v.pause(); });
    for (const id of ['cover','calendar','gift']) $('#'+id).hidden = id !== view;
    document.body.dataset.view = view;
    if (view==='calendar') renderCalendar();
    if (view!=='gift') document.title='AI SHEEP ADVENT — 10 подарков';
    window.scrollTo(0,0);
  }
  window.addEventListener('hashchange', route);

  const confetti = $('#confetti');
  if (!reduced) {
    for (let i=0;i<36;i++) {
      const p=document.createElement('i');
      p.style.left=Math.random()*100+'%';
      p.style.animationDuration=(9+Math.random()*12)+'s';
      p.style.animationDelay=(-Math.random()*20)+'s';
      p.style.width=(4+Math.random()*6)+'px';
      p.style.height=(6+Math.random()*9)+'px';
      confetti.appendChild(p);
    }
  }
  route();
})();
