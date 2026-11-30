(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  // localStorage bisa melempar error (mode privat / dimatikan), jadi semua akses dibungkus.
  const store = {
    get(key) {
      try { return JSON.parse(localStorage.getItem(key)) || []; } catch { return []; }
    },
    set(key, value) {
      try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* abaikan */ }
    },
  };
  const FAV = 'bimbim.fav';
  const RECENT = 'bimbim.recent';

  // ---------- Overlay loading saat form dikirim ----------
  document.addEventListener('submit', (e) => {
    const form = e.target;
    if (form.tagName !== 'FORM' || e.defaultPrevented) return;
    $('#loading-text').textContent = form.dataset.loadingText || 'Memproses…';
    $('#loading-overlay').hidden = false;
    $$('button[type="submit"], button:not([type])', form).forEach((b) => (b.disabled = true));
  });

  // ---------- Drawer menu (HP) ----------
  const menuBtn = $('.menu-btn');
  const setNav = (open) => {
    document.body.dataset.nav = open ? 'open' : 'closed';
    menuBtn.setAttribute('aria-expanded', open);
  };
  menuBtn.addEventListener('click', () => setNav(document.body.dataset.nav !== 'open'));
  $('[data-nav-close]').addEventListener('click', () => setNav(false));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setNav(false); });

  // ---------- Terakhir dipakai ----------
  const currentKey = document.body.dataset.toolKey;
  if (currentKey) store.set(RECENT, [currentKey, ...store.get(RECENT).filter((k) => k !== currentKey)].slice(0, 6));

  // ---------- Favorit ----------
  const syncFavs = () => {
    const favs = store.get(FAV);
    $$('[data-fav]').forEach((btn) => {
      const on = favs.includes(btn.dataset.fav);
      btn.setAttribute('aria-pressed', on);
      btn.setAttribute('aria-label', `${on ? 'Hapus dari' : 'Tambah ke'} favorit: ${btn.dataset.title}`);
    });
  };
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-fav]');
    if (!btn) return;
    const favs = store.get(FAV);
    store.set(FAV, favs.includes(btn.dataset.fav) ? favs.filter((k) => k !== btn.dataset.fav) : [...favs, btn.dataset.fav]);
    syncFavs();
    renderQuick();
  });

  // Baris "Favorit" / "Terakhir dipakai" di beranda: kartu disalin dari grid utama.
  function renderQuick() {
    $$('[data-quick]').forEach((section) => {
      const keys = store.get(section.dataset.quick === 'fav' ? FAV : RECENT);
      const list = $('[data-quick-list]', section);
      list.replaceChildren();
      keys.forEach((key) => {
        const card = $(`[data-all] .tool-card[data-tool-key="${key}"]`);
        if (card) list.append(card.cloneNode(true));
      });
      section.hidden = !list.children.length;
    });
    syncFavs();
  }
  renderQuick();

  // ---------- Palet pencarian (Ctrl/Cmd+K) ----------
  const dialog = $('#palette');
  const input = $('#palette-q');
  const list = $('#palette-list');
  const empty = $('#palette-empty');
  const tools = JSON.parse($('#palette-data').textContent);
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform);
  $$('.search-trigger kbd').forEach((k) => (k.textContent = isMac ? '⌘ K' : 'Ctrl K'));

  let items = [];
  let active = 0;

  const score = (tool, terms) => {
    const title = tool.title.toLowerCase();
    const hay = `${title} ${tool.keywords} ${tool.desc} ${tool.category}`.toLowerCase();
    if (!terms.every((t) => hay.includes(t))) return -1;
    return terms.reduce((s, t) => s + (title.startsWith(t) ? 3 : title.includes(t) ? 2 : 1), 0);
  };

  const render = () => {
    const terms = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (terms.length) {
      items = tools.map((t) => [t, score(t, terms)]).filter(([, s]) => s > 0).sort((a, b) => b[1] - a[1]).map(([t]) => t);
    } else {
      const byKey = Object.fromEntries(tools.map((t) => [t.key, t]));
      const first = [...store.get(FAV), ...store.get(RECENT)].filter((k, i, a) => byKey[k] && a.indexOf(k) === i).map((k) => byKey[k]);
      items = [...first, ...tools.filter((t) => !first.includes(t))];
    }
    active = 0;
    list.replaceChildren(...items.map((t, i) => {
      const li = document.createElement('li');
      li.role = 'option';
      li.id = `palette-opt-${i}`;
      li.setAttribute('aria-selected', i === 0);
      const a = document.createElement('a');
      a.href = t.url;
      a.innerHTML = '<strong></strong><span class="palette-cat"></span><small></small>';
      a.children[0].textContent = t.title;
      a.children[1].textContent = t.category;
      a.children[2].textContent = t.desc;
      li.append(a);
      li.addEventListener('mousemove', () => select(i, false));
      return li;
    }));
    empty.hidden = items.length > 0;
    input.setAttribute('aria-activedescendant', items.length ? 'palette-opt-0' : '');
  };

  const select = (i, scroll = true) => {
    if (!items.length) return;
    active = (i + items.length) % items.length;
    $$('#palette-list li').forEach((li, n) => li.setAttribute('aria-selected', n === active));
    input.setAttribute('aria-activedescendant', `palette-opt-${active}`);
    if (scroll) $(`#palette-opt-${active}`).scrollIntoView({ block: 'nearest' });
  };

  const openPalette = () => {
    setNav(false);
    input.value = '';
    render();
    if (!dialog.open) dialog.showModal();
    input.focus();
  };

  $$('[data-palette-open]').forEach((b) => b.addEventListener('click', openPalette));
  input.addEventListener('input', render);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); select(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); select(active - 1); }
    else if (e.key === 'Enter' && items[active]) { e.preventDefault(); location.href = items[active].url; }
  });
  dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });

  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); }
    else if (e.key === '/' && !typing) { e.preventDefault(); openPalette(); }
  });
})();
