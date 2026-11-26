(async () => {
  const { api, nav, card, esc, $, toast, initials, WA_LABEL } = Reel;
  await nav('profile');
  const AGE = { under_13: 'Under 13', '13_17': '13–17', '18_28': '18–28', '29_plus': '29+' };
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  const { user: u, stats, options } = await api('/api/profile');
  $('#idCard').innerHTML = `<div class="avatar">${esc(initials(u.name))}</div><h2>${esc(u.name)}</h2>
    <div class="muted small">${esc(u.email)}</div><div class="dim small" style="margin-bottom:18px">Member since ${new Date(u.member_since).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</div>
    <div class="stats"><div class="stat"><b>${stats.calls}</b><span>Calls</span></div><div class="stat"><b>${stats.suggestions}</b><span>Picks</span></div><div class="stat"><b>${stats.saved}</b><span>Saved</span></div></div>`;

  const f = $('#profileForm');
  f.name.value = u.name; f.phone.value = u.phone;
  f.age_group.innerHTML = '<option value="">Prefer not to say</option>' + options.age_groups.map((a) => `<option value="${a}">${AGE[a] || a}</option>`).join('');
  f.age_group.value = u.age_group || '';
  f.loved_titles.value = u.loved_titles || ''; f.disliked_titles.value = u.disliked_titles || '';
  f.whatsapp_opt_in.checked = u.whatsapp_opt_in;
  const chipSet = (el, opts, on) => { el.innerHTML = opts.map((o) => `<span class="chip ${on.includes(o) ? 'on' : ''}" data-v="${o}">${esc(cap(o))}</span>`).join(''); el.onclick = (e) => { const c = e.target.closest('.chip'); if (c) c.classList.toggle('on'); }; };
  chipSet($('#langs'), options.languages, u.languages); chipSet($('#genres'), options.genres, u.genres);
  const picked = (el) => [...el.querySelectorAll('.chip.on')].map((c) => c.dataset.v);

  f.onsubmit = async (e) => {
    e.preventDefault();
    const btn = $('#saveBtn'); btn.disabled = true;
    try {
      await api('/api/profile', { method: 'PUT', body: {
        name: f.name.value, phone: f.phone.value, age_group: f.age_group.value || null, languages: picked($('#langs')), genres: picked($('#genres')),
        loved_titles: f.loved_titles.value, disliked_titles: f.disliked_titles.value, whatsapp_opt_in: f.whatsapp_opt_in.checked } });
      toast('Profile saved. Riya will use this on your next call.');
      setTimeout(() => location.reload(), 900);
    } catch (err) { toast(err.message, true); } finally { btn.disabled = false; }
  };

  const list = await api('/api/watchlist');
  $('#myList').innerHTML = list.length ? `<div class="grid">${list.map(card).join('')}</div>` : '<p class="muted">Nothing saved yet. Tap + on any title to keep it here.</p>';

  const calls = await api('/api/calls');
  $('#history').innerHTML = calls.length ? `<div class="table-wrap"><table><thead><tr><th>When</th><th>Status</th><th>Picks</th><th>WhatsApp</th></tr></thead><tbody>
    ${calls.map((c) => { const wa = WA_LABEL[c.whatsapp_status]; return `<tr><td>${new Date(c.created_at).toLocaleString()}</td><td>${esc(c.outcome_label || c.stage_label)}</td>
      <td>${c.suggestions.map((s) => esc(s.title_name)).join(', ') || '<span class="dim">—</span>'}</td><td>${wa ? `<span class="tag ${wa[1]}">${wa[0]}</span>` : '<span class="dim">Off</span>'}</td></tr>`; }).join('')}
    </tbody></table></div>` : '<p class="muted">No calls yet.</p>';
})();
