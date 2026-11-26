(async () => {
  const { api, nav, card, poster, esc, ICONS, MOODS, ratingLine, $ } = Reel;
  await nav('browse');
  const state = { q: '', kind: '', mood: '' };
  let all = [];

  $('#searchIco').innerHTML = ICONS.search;
  $('#moods').innerHTML = `<span class="chip on" data-mood="">All moods</span>` +
    Object.entries(MOODS).map(([k, v]) => `<span class="chip" data-mood="${k}">${v}</span>`).join('');

  const SECTION_ORDER = [['family', 'Kids & family'], ['kids', 'Gen Alpha favourites'], ['desi', 'Telugu & Hindi hits'], ['anime_kdrama', 'Anime & K-drama'], ['genz', 'Gen Z & grown-ups']];

  function hero() {
    const top = [...all].filter((t) => t.fans).sort((a, b) => (b.imdb * b.fans) - (a.imdb * a.fans));
    const t = top[new Date().getDate() % Math.min(top.length, 8)];
    if (!t) return;
    $('#hero').innerHTML = `<div class="hero-bg" style="${Reel.posterStyle(t)}"></div>
      <div class="hero-art">${poster(t)}</div>
      <div class="hero-body">
        <div class="eyebrow">${ICONS.spark.replace('<svg', '<svg width="14" height="14"')} Fan favourite today</div>
        <h1>${esc(t.name)}</h1>
        <div class="meta">${ratingLine(t)}<span>·</span><span>${t.kind === 'series' ? 'Series' : 'Movie'}</span><span>·</span><span>${esc(t.runtime_label)}</span><span>·</span><span>${esc(t.language)}</span></div>
        <p>${esc(t.vibe)}</p>
        <div class="actions">
          <button class="btn btn-light" id="heroMore">${ICONS.play} View details</button>
          <button class="btn btn-ghost" data-save="${t.id}">${t.saved ? ICONS.check + ' In my list' : ICONS.plus + ' My list'}</button>
        </div>
      </div>`;
    $('#heroMore').onclick = () => Reel.showTitle(t.slug);
  }

  function render() {
    const filtered = state.q || state.kind || state.mood;
    let list = all;
    if (filtered) {
      const q = state.q.toLowerCase();
      list = all.filter((t) => (!q || t.name.toLowerCase().includes(q) || t.genres.some((g) => g.includes(q)) || (t.language || '').toLowerCase().includes(q))
        && (!state.kind || t.kind === state.kind) && (!state.mood || t.moods.includes(state.mood)));
      $('#rows').innerHTML = `<div class="row"><div class="row-head"><h2>${list.length} title${list.length === 1 ? '' : 's'}</h2><button class="btn btn-ghost btn-sm" id="clear">Clear filters</button></div>
        ${list.length ? `<div class="grid">${list.map(card).join('')}</div>` : `<div class="panel empty"><h3>Nothing matches that</h3><p class="muted">Try another mood, or let Riya find something for you.</p><button class="btn btn-primary" data-decide>${ICONS.phone} Let Riya decide</button></div>`}</div>`;
      $('#clear').onclick = () => { state.q = ''; state.kind = ''; state.mood = ''; $('#q').value = ''; syncControls(); render(); };
      return;
    }
    const topRated = [...all].sort((a, b) => (b.imdb || 0) - (a.imdb || 0)).slice(0, 12);
    const rows = [['Top rated right now', topRated], ...SECTION_ORDER.map(([k, label]) => [label, all.filter((t) => t.section === k)])];
    $('#rows').innerHTML = rows.filter(([, l]) => l.length).map(([label, l]) => `<section class="row"><div class="row-head"><h2>${esc(label)}</h2><span class="dim small">${l.length} titles</span></div>
      <div class="row-scroll">${l.map(card).join('')}</div></section>`).join('');
  }

  function syncControls() {
    document.querySelectorAll('#kind button').forEach((b) => b.classList.toggle('on', b.dataset.kind === state.kind));
    document.querySelectorAll('#moods .chip').forEach((c) => c.classList.toggle('on', c.dataset.mood === state.mood));
  }

  $('#kind').onclick = (e) => { const b = e.target.closest('button'); if (!b) return; state.kind = b.dataset.kind; syncControls(); render(); };
  $('#moods').onclick = (e) => { const c = e.target.closest('.chip'); if (!c) return; state.mood = c.dataset.mood; syncControls(); render(); };
  let h; $('#q').oninput = (e) => { clearTimeout(h); h = setTimeout(() => { state.q = e.target.value.trim(); render(); }, 150); };

  try {
    all = await api('/api/titles');
    hero(); render();
  } catch (e) { $('#rows').innerHTML = `<div class="panel empty"><h3>Couldn't load titles</h3><p class="muted">${esc(e.message)}</p></div>`; }
})();
