(async () => {
  const { api, nav, poster, posterStyle, esc, ICONS, MOODS, WA_LABEL, ratingLine, $ } = Reel;
  await nav('suggestions');
  const GROUP = { solo: 'Solo', friends: 'With friends', date: 'Date night', family_with_kids: 'Family + kids', family_adults: 'Family' };
  const fmtDate = (iso) => new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const fmtDur = (s) => (s ? `${Math.floor(s / 60)}m ${s % 60}s` : '');

  function pick(s) {
    const t = s.title;
    const art = t ? `<div class="card-t" data-slug="${esc(t.slug)}">${poster(t)}</div>`
      : `<div class="poster" style="${posterStyle({ name: s.title_name })}"><div></div><div class="p-title">${esc(s.title_name)}</div></div>`;
    return `<div class="pick-card">${s.chosen ? '<span class="chosen">You chose this</span>' : ''}
${art}
      <div class="card-meta"><span class="tag">Pick ${s.rank}</span>${t ? ratingLine(t) : '<span class="dim">Not in catalog</span>'}</div>
      <div class="pick-actions">
        <button class="btn btn-ghost btn-sm" data-watched="${s.id}">${s.watched ? ICONS.check.replace('<svg', '<svg width="14"') + ' Watched' : 'Mark watched'}</button>
        ${t ? `<button class="btn btn-ghost btn-sm" data-save="${t.id}" title="My list">${t.saved ? ICONS.check : ICONS.plus}</button>` : ''}
      </div></div>`;
  }

  function session(c) {
    const live = ['requested', 'ringing', 'on_call', 'analysing'].includes(c.stage);
    const wa = WA_LABEL[c.whatsapp_status];
    const tags = [
      c.mood && MOODS[c.mood] ? `<span class="tag">Mood: ${MOODS[c.mood]}</span>` : '',
      c.watch_group && GROUP[c.watch_group] ? `<span class="tag">${GROUP[c.watch_group]}</span>` : '',
      live ? `<span class="tag info">${esc(c.stage_label)}</span>` : c.outcome_label ? `<span class="tag ${c.outcome && c.outcome.includes('chosen') ? 'ok' : ''}">${esc(c.outcome_label)}</span>` : '',
      wa ? `<span class="tag ${wa[1]}">${wa[0]}</span>` : '',
    ].join(' ');
    const body = c.suggestions.length ? `<div class="grid">${c.suggestions.map(pick).join('')}</div>`
      : live ? `<div class="muted">Riya is still on it. Picks will appear here when the call ends. <button class="btn btn-ghost btn-sm" data-sync="${c.id}">Refresh</button></div>`
      : `<div class="muted">No titles were picked on this call.</div>`;
    return `<article class="panel session">
      <div class="session-head"><div><h3>Call on ${fmtDate(c.created_at)}</h3><div class="dim small">${esc(c.phone)}${c.duration_seconds ? ' · ' + fmtDur(c.duration_seconds) : ''}</div></div><div class="chips">${tags}</div></div>
      ${c.summary ? `<p class="summary">${esc(c.summary)}</p>` : ''}
      ${body}
    </article>`;
  }

  async function load() {
    const calls = await api('/api/suggestions');
    const picks = calls.flatMap((c) => c.suggestions);
    $('#stats').innerHTML = `<div class="stat"><b>${calls.length}</b><span>Calls with Riya</span></div>
      <div class="stat"><b>${picks.length}</b><span>Titles suggested</span></div>
      <div class="stat"><b>${picks.filter((p) => p.watched).length}</b><span>Watched</span></div>`;
    $('#list').innerHTML = calls.length ? calls.map(session).join('') : `<div class="panel empty">
      <div class="ico">${ICONS.film}</div><h3>No suggestions yet</h3>
      <p class="muted">Tap <b>Let Riya decide</b>. She'll call, ask a few quick questions and save her picks here.</p>
      <button class="btn btn-primary" data-decide>${ICONS.phone} Let Riya decide</button></div>`;
    if (calls.some((c) => ['requested', 'ringing', 'on_call', 'analysing'].includes(c.stage))) setTimeout(load, 8000);
  }

  document.addEventListener('click', async (e) => {
    const w = e.target.closest('[data-watched]');
    if (w) { await api(`/api/suggestions/${w.dataset.watched}/watched`, { method: 'POST' }); load(); }
    const s = e.target.closest('[data-sync]');
    if (s) { try { await api(`/api/calls/${s.dataset.sync}/sync`, { method: 'POST' }); } catch (err) { Reel.toast(err.message, true); } load(); }
  });
  document.addEventListener('reel:call-done', load);
  load().catch((e) => { $('#list').innerHTML = `<div class="panel empty"><h3>Couldn't load</h3><p class="muted">${esc(e.message)}</p></div>`; });
})();
