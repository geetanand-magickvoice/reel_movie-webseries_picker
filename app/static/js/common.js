/* Shared helpers: API, nav, posters, title detail modal, toast and the "Let Riya decide" call flow. */
const Reel = (() => {
  const ICONS = {
    play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.6-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>',
    phone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/></svg>',
    x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    spark: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l1.9 5.6L19.5 9.5l-5.6 1.9L12 17l-1.9-5.6L4.5 9.5l5.6-1.9L12 2zm7 12 .9 2.6 2.6.9-2.6.9L19 21l-.9-2.6-2.6-.9 2.6-.9L19 14z"/></svg>',
    film: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M7 3v18M17 3v18M3 8h4M3 16h4M17 8h4M17 16h4"/></svg>',
    wa: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm5.3 14.1c-.2.6-1.3 1.2-1.8 1.2-.5.1-1 .2-3.3-.7-2.8-1.1-4.6-4-4.7-4.2-.1-.2-1.1-1.5-1.1-2.9s.7-2.1 1-2.4c.3-.3.6-.3.8-.3h.6c.2 0 .4 0 .6.5l.9 2.1c.1.2.1.3 0 .5l-.3.5-.4.4c-.1.1-.3.3-.1.6.2.3.8 1.3 1.7 2.1 1.2 1 2.1 1.3 2.4 1.5.3.1.5.1.6-.1l.9-1c.2-.3.4-.2.6-.1l2 .9c.3.1.5.2.5.3.1.2.1.7-.1 1.3z"/></svg>',
  };

  const MOODS = { laugh: 'Laugh', cry: 'Cry', scared: 'Scared', cozy: 'Cozy', mind_blown: 'Mind-blown', hyped: 'Hyped', romantic: 'Romantic' };
  const WA_LABEL = { scheduled: ['WhatsApp queued', 'info'], sent: ['Sent on WhatsApp', 'wa'], skipped: ['WhatsApp skipped', ''], failed: ['WhatsApp failed', 'bad'] };
  let me = null;

  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const $ = (sel, root = document) => root.querySelector(sel);

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      method: opts.method || 'GET',
      headers: opts.body ? { 'Content-Type': 'application/json' } : {},
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      credentials: 'same-origin',
    });
    let data = null;
    try { data = await res.json(); } catch { /* empty */ }
    if (res.status === 401 && !path.startsWith('/api/auth/')) { location.href = '/login'; throw new Error('Please sign in'); }
    if (!res.ok) {
      const d = data && data.detail;
      const msg = typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => x.msg).join(', ') : 'Something went wrong';
      throw new Error(msg);
    }
    return data;
  }

  function toast(msg, bad = false) {
    let t = $('.toast');
    if (!t) { t = document.createElement('div'); t.className = 'toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.toggle('bad', bad); t.classList.add('show');
    clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 3200);
  }

  /* ── posters (generated art, stable per title) ─────────────── */
  function hue(str) { let h = 0; for (const c of str) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
  function posterStyle(t) {
    const h = hue(t.slug || t.name || 'x');
    return `background:linear-gradient(155deg,hsl(${h} 70% 42%) 0%,hsl(${(h + 40) % 360} 65% 24%) 55%,hsl(${(h + 70) % 360} 60% 10%) 100%)`;
  }
  function poster(t, extra = '') {
    const glyph = (t.name || '?').replace(/^(the|a)\s+/i, '').trim()[0] || '?';
    const kind = t.kind === 'series' ? 'Series' : 'Movie';
    return `<div class="poster" style="${posterStyle(t)}">${extra}
      <span class="glyph">${esc(glyph)}</span>
      <div class="p-top"><span class="p-badge">${kind}</span><span class="p-badge">${esc(t.age_rating === 'All' ? 'U' : t.age_rating)}</span></div>
      <div><div class="p-title">${esc(t.name)}</div><div class="p-sub">${esc((t.genres || []).slice(0, 2).join(' · '))}</div></div>
    </div>`;
  }
  function ratingLine(t) {
    return [t.imdb ? `<span class="star">★ ${t.imdb.toFixed(1)}</span>` : '', t.fans ? `<span>${t.fans}% fans</span>` : ''].filter(Boolean).join('');
  }
  function card(t) {
    return `<div class="card-t" data-slug="${esc(t.slug)}">${poster(t)}
      <div class="card-meta">${ratingLine(t)}<button class="save-dot ${t.saved ? 'on' : ''}" data-save="${t.id}" title="My list">${t.saved ? ICONS.check : ICONS.plus}</button></div></div>`;
  }

  /* ── overlay helper ────────────────────────────────────────── */
  function openModal(html, cls = '') {
    let o = $('#overlay');
    if (!o) {
      o = document.createElement('div'); o.id = 'overlay'; o.className = 'overlay';
      o.addEventListener('click', (e) => { if (e.target === o) closeModal(); });
      document.body.appendChild(o);
    }
    o.innerHTML = `<div class="modal ${cls}"><button class="modal-x" aria-label="Close">${ICONS.x}</button>${html}</div>`;
    $('.modal-x', o).onclick = closeModal;
    o.classList.add('open');
    document.body.style.overflow = 'hidden';
    return o;
  }
  function closeModal() {
    const o = $('#overlay'); if (!o) return;
    o.classList.remove('open'); document.body.style.overflow = '';
    if (o._onClose) { o._onClose(); o._onClose = null; }
  }
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

  async function toggleSave(id, btn) {
    try {
      const r = await api(`/api/watchlist/${id}`, { method: 'POST' });
      document.querySelectorAll(`[data-save="${id}"]`).forEach((b) => {
        b.classList.toggle('on', r.saved);
        if (b.classList.contains('save-dot')) b.innerHTML = r.saved ? ICONS.check : ICONS.plus;
        else b.innerHTML = r.saved ? `${ICONS.check} In my list` : `${ICONS.plus} My list`;
      });
      toast(r.saved ? 'Added to My list' : 'Removed from My list');
      return r.saved;
    } catch (e) { toast(e.message, true); }
  }

  async function showTitle(slug) {
    const t = await api(`/api/titles/${encodeURIComponent(slug)}`);
    const moods = (t.moods || []).map((m) => `<span class="tag">${esc(MOODS[m] || m)}</span>`).join(' ');
    openModal(`<div class="detail">
      <div>${poster(t)}</div>
      <div>
        <span class="tag brand">${esc(t.section_label)}</span>
        <h2>${esc(t.name)}</h2>
        <div class="muted small">${t.kind === 'series' ? 'Series' : 'Movie'} · ${esc(t.runtime_label || '')} · ${esc(t.language || '')}</div>
        <p class="vibe">${esc(t.vibe)}</p>
        <div class="facts">
          <div class="fact"><b class="star">${t.imdb ? '★ ' + t.imdb.toFixed(1) : '—'}</b><span>IMDb</span></div>
          <div class="fact"><b>${t.fans ? t.fans + '%' : '—'}</b><span>Fans love it</span></div>
          <div class="fact"><b>${esc(t.age_rating === 'All' ? 'All ages' : t.age_rating)}</b><span>Age</span></div>
        </div>
        <div class="label">Genres</div><div class="chips" style="margin-bottom:14px">${t.genres.map((g) => `<span class="tag">${esc(g)}</span>`).join(' ')}</div>
        <div class="label">Watch it when you want to</div><div class="chips" style="margin-bottom:22px">${moods}</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <button class="btn btn-ghost" data-save="${t.id}">${t.saved ? ICONS.check + ' In my list' : ICONS.plus + ' My list'}</button>
          <button class="btn btn-primary" data-decide>${ICONS.phone} Not sure? Let Riya decide</button>
        </div>
      </div></div>`);
  }

  // Global click delegation for cards, save buttons and decide buttons.
  document.addEventListener('click', (e) => {
    const save = e.target.closest('[data-save]');
    if (save) { e.stopPropagation(); toggleSave(save.dataset.save, save); return; }
    if (e.target.closest('[data-decide]')) { openDecide(); return; }
    const c = e.target.closest('.card-t[data-slug]');
    if (c) showTitle(c.dataset.slug).catch((err) => toast(err.message, true));
  });

  /* ── nav ───────────────────────────────────────────────────── */
  function initials(name) { return (name || '?').split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase(); }
  async function nav(active) {
    me = await api('/api/auth/me');
    const el = document.createElement('header'); el.className = 'nav';
    el.innerHTML = `<div class="wrap">
      <a href="/" class="logo"><span class="logo-mark">${ICONS.play}</span><span>Reel</span></a>
      <nav class="nav-links">
        <a href="/" class="${active === 'browse' ? 'on' : ''}">Browse</a>
        <a href="/suggestions" class="${active === 'suggestions' ? 'on' : ''}">Suggestions<span class="count" id="sugCount" hidden></span></a>
        <a href="/profile" class="${active === 'profile' ? 'on' : ''}">Profile</a>
      </nav>
      <div class="nav-user"><button class="avatar" id="avatarBtn" aria-label="Account">${esc(initials(me.name))}</button>
        <div class="menu" id="userMenu"><div class="who"><b>${esc(me.name)}</b><div class="dim small">${esc(me.email)}</div></div>
          <a href="/profile">Profile & preferences</a><a href="/suggestions">My suggestions</a><button id="logoutBtn">Sign out</button></div></div>
    </div>`;
    document.body.prepend(el);
    $('#avatarBtn').onclick = (e) => { e.stopPropagation(); $('#userMenu').classList.toggle('open'); };
    document.addEventListener('click', () => $('#userMenu')?.classList.remove('open'));
    $('#logoutBtn').onclick = async () => { await api('/api/auth/logout', { method: 'POST' }); location.href = '/login'; };
    decideBar();
    api('/api/calls').then((calls) => {
      const n = calls.reduce((a, c) => a + c.suggestions.length, 0);
      if (n) { const b = $('#sugCount'); b.textContent = n; b.hidden = false; }
    }).catch(() => {});
    return me;
  }

  /* ── "Let Riya decide" ─────────────────────────────────────── */
  function decideBar() {
    const bar = document.createElement('div'); bar.className = 'decide';
    bar.innerHTML = `<span class="pulse"></span><div class="txt"><b>Can't decide what to watch?</b><span>Riya calls you, asks a few questions and picks 1–2 titles in ~2 min.</span></div>
      <button class="btn" data-decide>${ICONS.phone} Let Riya decide</button>`;
    document.body.appendChild(bar);
  }

  const STEPS = ['ringing', 'on_call', 'analysing', 'done'];
  function stepsHtml(stage) {
    const idx = STEPS.indexOf(stage);
    return `<div class="steps">${['Ringing', 'On call', 'Picking', 'Ready'].map((l, i) => `<div class="${i <= idx ? 'on' : ''}"><i></i>${l}</div>`).join('')}</div>`;
  }

  async function openDecide() {
    let status = { ready: false, missing: [] };
    try { status = await api('/api/calls/status'); } catch { /* ignore */ }
    const phone = me ? me.phone : '';
    const notReady = status.ready ? '' : `<div class="notice">Calling isn't set up on this server yet. Add <code>${status.missing.map(esc).join('</code>, <code>')}</code> to <code>.env</code> and restart.</div>`;
    const o = openModal(`<div class="callbox">
      <div class="call-ring">${ICONS.phone}</div>
      <h3>Let Riya pick for you</h3>
      <p>Riya, our movie buddy, will call you now. She'll ask about your mood, who's watching and how much time you have, then suggest one or two titles. Talk in English, Hindi or Telugu.</p>
      ${notReady}
      <div class="phone-line"><div><div class="dim small">Calling</div><b>${esc(phone)}</b></div><a class="btn btn-ghost btn-sm" href="/profile">Change</a></div>
      ${status.whatsapp && me.whatsapp_opt_in ? `<div class="phone-line"><div class="small" style="display:flex;gap:8px;align-items:center;color:var(--wa)"><span style="width:18px;height:18px;display:inline-block">${ICONS.wa}</span> Your picks will also come on WhatsApp after the call</div></div>` : ''}
      <label class="check"><input type="checkbox" id="consent"> I agree to receive an automated AI call${status.whatsapp ? ' and a WhatsApp message' : ''} on this number. The call may be recorded.</label>
      <button class="btn btn-primary" id="callNow" style="width:100%" disabled>${ICONS.phone} Call me now</button>
    </div>`, 'narrow');
    const btn = $('#callNow', o);
    $('#consent', o).onchange = (e) => { btn.disabled = !e.target.checked || !status.ready; };
    btn.onclick = async () => {
      btn.disabled = true; btn.textContent = 'Starting call…';
      try { const call = await api('/api/calls', { method: 'POST' }); trackCall(call); }
      catch (e) { btn.disabled = false; btn.innerHTML = `${ICONS.phone} Call me now`; toast(e.message, true); }
    };
  }

  function renderCallState(call) {
    const box = $('#overlay .callbox'); if (!box) return;
    const live = ['requested', 'ringing', 'on_call', 'analysing'].includes(call.stage);
    const ringCls = call.stage === 'done' ? 'done' : call.stage === 'failed' ? 'fail' : 'live';
    const copy = {
      requested: ['Calling you…', 'Pick up when your phone rings.'],
      ringing: ['Your phone is ringing', `Riya is calling ${esc(call.phone)}. Pick up!`],
      on_call: ['You\'re on with Riya', 'Chat away. This page updates by itself.'],
      analysing: ['Riya is wrapping up', 'Saving your picks to Suggestions…'],
      done: ['Your picks are ready', call.outcome_label ? esc(call.outcome_label) : 'Here\'s what Riya suggested.'],
      failed: ['The call didn\'t connect', esc(call.error || 'No answer or the line was busy. Try again in a bit.')],
    }[call.stage] || [call.stage_label, ''];
    const wa = WA_LABEL[call.whatsapp_status];
    const picks = call.suggestions.length ? `<div class="picks">${call.suggestions.map((s) => `<div class="pick-card">${s.chosen ? '<span class="chosen">Your pick</span>' : ''}${s.title ? `<div class="card-t" data-slug="${esc(s.title.slug)}">${poster(s.title)}</div>` : `<div class="poster" style="${posterStyle({ name: s.title_name })}"><div></div><div class="p-title">${esc(s.title_name)}</div></div>`}</div>`).join('')}</div>` : '';
    box.innerHTML = `<div class="call-ring ${ringCls}">${call.stage === 'done' ? ICONS.check : ICONS.phone}</div>
      <h3>${copy[0]}</h3><p>${copy[1]}</p>
      ${live ? stepsHtml(call.stage === 'requested' ? 'ringing' : call.stage) : ''}
      ${picks}
      ${wa ? `<p style="margin-top:6px"><span class="tag ${wa[1]}">${wa[0]}</span></p>` : ''}
      ${call.stage === 'done' ? '<a class="btn btn-primary" href="/suggestions" style="width:100%">See all suggestions</a>' : ''}
      ${call.stage === 'failed' ? '<button class="btn btn-ghost" style="width:100%" id="closeCall">Close</button>' : ''}
      ${live ? '<p class="dim small" style="margin:14px 0 0">You can close this. Your picks will show up under Suggestions.</p>' : ''}`;
    const c = $('#closeCall'); if (c) c.onclick = closeModal;
  }

  function trackCall(call) {
    renderCallState(call);
    let stopped = false;
    const o = $('#overlay'); o._onClose = () => { stopped = true; };
    const tick = async () => {
      if (stopped) return;
      try {
        call = await api(`/api/calls/${call.id}`);
        renderCallState(call);
        if (call.stage === 'done') document.dispatchEvent(new CustomEvent('reel:call-done', { detail: call }));
      } catch { /* keep polling */ }
      if (!stopped && !['done', 'failed'].includes(call.stage)) setTimeout(tick, 4000);
    };
    setTimeout(tick, 4000);
  }

  return { api, toast, nav, card, poster, posterStyle, ratingLine, showTitle, openModal, closeModal, esc, ICONS, MOODS, WA_LABEL, $, me: () => me, initials, openDecide };
})();
