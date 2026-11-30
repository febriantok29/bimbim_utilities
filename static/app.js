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
  // ---------- Dropzone: meningkatkan semua <input type="file"> ----------
  // Tanpa JS input native tetap berfungsi. Tambahkan data-native untuk melewati peningkatan ini.
  const fmtSize = (n) => (n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`);
  const ACCEPT_LABELS = { 'image/*': 'Gambar', 'video/*': 'Video', 'audio/*': 'Audio' };
  const acceptLabel = (accept) => accept.split(',').map((t) => t.trim()).filter(Boolean)
    .map((t) => ACCEPT_LABELS[t] || t.replace(/^\./, '').toUpperCase()).join(', ');
  const accepts = (file, accept) => {
    const tokens = accept.split(',').map((t) => t.trim().toLowerCase()).filter(Boolean);
    if (!tokens.length) return true;
    const name = file.name.toLowerCase();
    return tokens.some((t) => (t.startsWith('.') ? name.endsWith(t) : t.endsWith('/*') ? file.type.startsWith(t.slice(0, -1)) : file.type === t));
  };

  function enhanceFileInput(input) {
    const multiple = input.multiple;
    const accept = input.getAttribute('accept') || '';
    let files = [];
    let syncing = false;

    const zone = document.createElement('div');
    zone.className = 'dropzone';
    zone.tabIndex = 0;
    zone.setAttribute('role', 'button');
    zone.innerHTML = `<span class="dz-icon"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M12 16V4M7 9l5-5 5 5M4 20h16"/></svg></span><span class="dz-title">Seret file ke sini, atau <u>pilih file</u></span><span class="dz-hint"></span>`;
    const hint = $('.dz-hint', zone);
    const baseHint = [accept && acceptLabel(accept), multiple && 'bisa banyak file'].filter(Boolean).join(' · ');
    hint.textContent = baseHint;

    const list = document.createElement('ul');
    list.className = 'dz-files';

    input.before(zone);
    zone.after(list);
    input.classList.add('dz-input');
    zone.append(input);

    const commit = () => {
      const dt = new DataTransfer();
      files.forEach((f) => dt.items.add(f));
      syncing = true;
      input.files = dt.files;
      input.dispatchEvent(new Event('change', { bubbles: true }));
      syncing = false;
      render();
    };

    const add = (incoming) => {
      const picked = [...incoming];
      const ok = picked.filter((f) => accepts(f, accept));
      const key = (f) => `${f.name}|${f.size}|${f.lastModified}`;
      const next = multiple ? [...files, ...ok.filter((f) => !files.some((x) => key(x) === key(f)))] : ok.slice(0, 1);
      hint.textContent = ok.length < picked.length ? `${picked.length - ok.length} file dilewati, format harus ${acceptLabel(accept)}` : baseHint;
      hint.classList.toggle('is-error', ok.length < picked.length);
      if (!ok.length && picked.length) return;
      files = next;
      commit();
    };

    const render = () => {
      list.replaceChildren(...files.map((f, i) => {
        const li = document.createElement('li');
        const thumb = document.createElement(f.type.startsWith('image/') ? 'img' : 'span');
        thumb.className = 'dz-thumb';
        if (thumb.tagName === 'IMG') { thumb.src = URL.createObjectURL(f); thumb.alt = ''; thumb.onload = () => URL.revokeObjectURL(thumb.src); }
        else thumb.textContent = (f.name.split('.').pop() || 'file').slice(0, 4).toUpperCase();
        const name = document.createElement('span');
        name.className = 'dz-name';
        name.textContent = multiple && files.length > 1 ? `${i + 1}. ${f.name}` : f.name;
        const size = document.createElement('span');
        size.className = 'dz-size';
        size.textContent = fmtSize(f.size);
        const rm = document.createElement('button');
        rm.type = 'button';
        rm.className = 'dz-remove';
        rm.setAttribute('aria-label', `Hapus ${f.name}`);
        rm.textContent = '✕';
        rm.addEventListener('click', () => { files = files.filter((x) => x !== f); commit(); zone.focus(); });
        li.append(thumb, name, size, rm);
        return li;
      }));
      zone.classList.toggle('has-files', files.length > 0);
    };

    // preventDefault supaya <label> pembungkus tidak membuka dialog dua kali
    zone.addEventListener('click', (e) => { if (e.target !== input) { e.preventDefault(); input.click(); } });
    zone.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    input.addEventListener('change', () => { if (!syncing) add(input.files); });
    ['dragenter', 'dragover'].forEach((t) => zone.addEventListener(t, (e) => { e.preventDefault(); zone.classList.add('is-over'); }));
    ['dragleave', 'drop'].forEach((t) => zone.addEventListener(t, () => zone.classList.remove('is-over')));
    zone.addEventListener('drop', (e) => { e.preventDefault(); add(e.dataTransfer.files); });
  }

  $$('input[type="file"]:not([data-native])').forEach(enhanceFileInput);

  // File yang dijatuhkan di luar dropzone akan membuka file itu dan membuang form, jadi diblokir.
  ['dragover', 'drop'].forEach((t) => window.addEventListener(t, (e) => { if (e.dataTransfer && [...e.dataTransfer.types].includes('Files')) e.preventDefault(); }));
})();
