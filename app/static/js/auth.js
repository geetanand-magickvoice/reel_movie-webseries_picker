(async () => {
  const { esc, poster, $ } = Reel;
  // Decorative poster wall (public endpoint not needed: generated from a fixed list).
  const names = ['Toy Story', 'Bluey', 'Coco', 'Spirited Away', 'Inside Out 2', 'Paddington 2', 'Arcane', 'Baahubali', 'RRR', 'Queen of Tears', 'Your Name', 'Encanto', 'Stranger Things', 'Up', 'Wednesday', 'Jujutsu Kaisen', 'Interstellar', '3 Idiots', 'Frozen', 'Kung Fu Panda'];
  const wall = $('#wall');
  if (wall) wall.innerHTML = [...names, ...names].map((n, i) => poster({ name: n, slug: n + i, kind: i % 3 ? 'movie' : 'series', age_rating: 'All', genres: [] })).join('');

  const form = $('#authForm');
  const mode = form.dataset.mode;
  form.onsubmit = async (e) => {
    e.preventDefault();
    const err = $('#err'); err.classList.remove('show');
    const btn = form.querySelector('button[type=submit]'); btn.disabled = true;
    const body = Object.fromEntries(new FormData(form));
    try {
      const res = await fetch(`/api/auth/${mode}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) { const d = data.detail; throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join(', ') : 'Something went wrong'); }
      location.href = '/';
    } catch (ex) { err.textContent = ex.message; err.classList.add('show'); btn.disabled = false; }
  };
})();
