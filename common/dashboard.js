// Shared presentation-only interactions. The page is fully readable without this file:
// all rows, detail rows and chart data tables are in the HTML; JS only sorts, collapses, copies and shows tooltips.
document.documentElement.classList.add('js');

// Row groups: a main row plus its optional detail row, so both move and hide together.
const groups = (tb) => [...tb.rows].filter((r) => !r.classList.contains('d-detail'))
  .map((r) => (r.nextElementSibling?.classList.contains('d-detail') ? [r, r.nextElementSibling] : [r]));

// Show more / fewer: tables and lists with data-limit show the first N items until expanded.
function applyLimit(el) {
  const n = +el.dataset.limit, open = el.dataset.open === '1';
  const items = el.tBodies ? groups(el.tBodies[0]) : [...el.children].map((li) => [li]);
  items.forEach((g, i) => g.forEach((r) => r.classList.toggle('d-hide', !open && i >= n)));
  const b = el._more;
  if (b) b.textContent = open ? 'Show fewer' : `Show all ${items.length}${el.tBodies ? ' rows' : ''}`;
}
document.querySelectorAll('[data-limit]').forEach((el) => {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'd-more';
  b.addEventListener('click', () => { el.dataset.open = el.dataset.open === '1' ? '0' : '1'; applyLimit(el); b.setAttribute('aria-expanded', el.dataset.open === '1'); });
  b.setAttribute('aria-expanded', 'false');
  el._more = b; (el.closest('.d-scroll') || el).after(b); applyLimit(el);
});

// Sorting by the typed data-v value (never the display text). Missing values (data-na) always sort last.
document.querySelectorAll('table[data-sort]').forEach((t) => {
  const heads = [...t.tHead.rows[0].cells];
  heads.forEach((th, i) => {
    if (!th.dataset.type) return;
    const b = document.createElement('button');
    b.type = 'button'; b.append(...th.childNodes); th.append(b);
    b.addEventListener('click', () => {
      const cur = th.getAttribute('aria-sort'), dir = cur ? (cur === 'ascending' ? 'descending' : 'ascending') : (th.dataset.type === 'num' ? 'descending' : 'ascending');
      heads.forEach((h) => h.removeAttribute('aria-sort')); th.setAttribute('aria-sort', dir);
      const num = th.dataset.type === 'num', s = dir === 'ascending' ? 1 : -1;
      const key = (g) => { const c = g[0].cells[i]; return c.hasAttribute('data-v') ? c.dataset.v : null; };
      const tb = t.tBodies[0];
      groups(tb).sort((a, b) => {
        const x = key(a), y = key(b);
        if (x === null || y === null) return (x === null) - (y === null);
        if (num && !isNaN(+x) && !isNaN(+y)) return s * (+x - +y);
        return s * x.localeCompare(y, undefined, { numeric: true });
      }).forEach((g) => g.forEach((r) => tb.appendChild(r)));
      if (t.dataset.limit) applyLimit(t);
    });
  });
});

// Expandable detail rows.
document.querySelectorAll('td.d-tog').forEach((td) => {
  const det = td.parentElement.nextElementSibling;
  if (!det?.classList.contains('d-detail')) return;
  const b = document.createElement('button');
  b.type = 'button'; b.textContent = 'Details'; b.setAttribute('aria-expanded', 'false');
  b.addEventListener('click', () => { const o = det.classList.toggle('d-open'); b.setAttribute('aria-expanded', o); b.textContent = o ? 'Hide' : 'Details'; });
  td.append(b);
});

// Copy full addresses. Clipboard API first; then the legacy copy command; if both are unavailable or refused,
// the full address is shown and selected so it can be copied by hand.
async function copyText(text) {
  try {
    if (navigator.clipboard?.writeText) { await navigator.clipboard.writeText(text); return true; }
  } catch (e) { /* permission refused or not a secure context: fall through */ }
  const ta = Object.assign(document.createElement('textarea'), { value: text, readOnly: true });
  ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
  document.body.append(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
  ta.remove();
  return ok;
}
document.querySelectorAll('.d-addr[data-copy]').forEach((a) => {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'd-copy'; b.textContent = 'Copy'; b.setAttribute('aria-label', `Copy address ${a.dataset.copy}`);
  b.setAttribute('aria-live', 'polite');
  b.addEventListener('click', async () => {
    const ok = await copyText(a.dataset.copy);
    b.dataset.state = ok ? 'ok' : 'fail';
    if (ok) {
      b.textContent = 'Copied';
      setTimeout(() => { b.textContent = 'Copy'; delete b.dataset.state; }, 1400);
    } else {
      b.textContent = 'Copy unavailable: address selected';
      a.textContent = a.dataset.copy;
      getSelection().selectAllChildren(a);
    }
  });
  a.after(b);
});

// Section navigation: mark the section in view.
const navLinks = [...document.querySelectorAll('.d-nav a')];
if (navLinks.length && 'IntersectionObserver' in window) {
  const byId = new Map(navLinks.map((l) => [decodeURIComponent(l.hash.slice(1)), l]));
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    navLinks.forEach((l) => l.removeAttribute('aria-current'));
    byId.get(e.target.id)?.setAttribute('aria-current', 'location');
  }), { rootMargin: '-20% 0px -70% 0px' });
  byId.forEach((_, id) => { const s = document.getElementById(id); if (s) io.observe(s); });
}

// Chart tooltips: exact values for the hovered column / band (data tables under each chart hold the same values).
const tip = Object.assign(document.createElement('div'), { className: 'd-tip', hidden: true });
tip.setAttribute('role', 'status');
document.body.append(tip);
document.querySelectorAll('[data-tip]').forEach((el) => {
  const show = (e) => {
    tip.textContent = el.dataset.tip; tip.hidden = false; el.classList.add('d-on');
    const r = el.getBoundingClientRect(), w = tip.offsetWidth;
    const x = e?.clientX ?? r.left + r.width / 2;
    tip.style.left = `${Math.max(8, Math.min(innerWidth - w - 8, x + 12))}px`;
    tip.style.top = `${Math.max(8, (e?.clientY ?? r.top) - tip.offsetHeight - 12)}px`;
  };
  const hide = () => { tip.hidden = true; el.classList.remove('d-on'); };
  el.addEventListener('mousemove', show); el.addEventListener('mouseleave', hide);
  el.addEventListener('click', show);  // touch
});
document.addEventListener('scroll', () => { tip.hidden = true; }, { passive: true });
document.addEventListener('click', (e) => { if (!e.target.closest('[data-tip]')) tip.hidden = true; });
