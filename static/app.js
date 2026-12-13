(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  // localStorage can throw (private mode / disabled), so every access is wrapped.
  const store = {
    get(key) {
      try { return JSON.parse(localStorage.getItem(key)) || []; } catch { return []; }
    },
    set(key, value) {
      try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* ignore */ }
    },
  };
  const FAV = 'bimbim.fav';
  const RECENT = 'bimbim.recent';

  // ---------- A form is submitted: a skeleton fills the page while the result loads, then the page is swapped ----------
  // Placeholder for the result, shaped by form[data-skeleton] (templates/_skeletons.html).
  function showSkeleton(form) {
    const tpl = document.getElementById(`sk-${form.dataset.skeleton || 'single'}`);
    const box = document.createElement('section');
    box.className = 'result sk-region';
    box.setAttribute('role', 'status');
    box.setAttribute('aria-busy', 'true');
    const text = document.createElement('p');
    text.className = 'hint';
    text.textContent = form.dataset.loadingText || 'Memproses…';
    box.append(text);
    if (tpl) box.append(tpl.content.cloneNode(true));
    $('.page').append(box);
    box.scrollIntoView({ block: 'nearest' });
    return box;
  }
  // form.action would return a control when a button is named "action" (pdf extract), so the attribute is read instead.
  const busyButtons = (form) => $$('button[type="submit"], button:not([type])', form);

  // Scripts that arrive through DOMParser never run, so they are re-created. The braces keep top-level const/let from
  // clashing with the first run of the same script (function declarations still become global, as the inline handlers need).
  function reviveScripts(root) {
    $$('script:not([src]):not([type])', root).forEach((old) => {
      const fresh = document.createElement('script');
      fresh.textContent = `{\n${old.textContent}\n}`;
      old.replaceWith(fresh);
    });
  }

  // Everything that must be set up again on content that was just swapped in.
  function enhancePage(root) {
    $$('input[type="file"]:not([data-native])', root).forEach(enhanceFileInput);
    loadLazy(root);
  }

  document.addEventListener('submit', async (e) => {
    const form = e.target;
    if (form.tagName !== 'FORM' || e.defaultPrevented || (form.getAttribute('method') || '').toLowerCase() !== 'post' || !$('.page')?.contains(form)) return;
    e.preventDefault();
    const body = new FormData(form, e.submitter);
    const hidden = $$('.page > .result').filter((r) => !r.contains(form));
    hidden.forEach((r) => (r.hidden = true));
    busyButtons(form).forEach((b) => (b.disabled = true));
    const sk = showSkeleton(form);
    try {
      const res = await fetch(form.getAttribute('action') || location.href, { method: 'POST', body });
      const doc = new DOMParser().parseFromString(await res.text(), 'text/html');
      const next = $('.page', doc);
      if (!next) throw new Error(res.status);
      $('.flashes')?.remove();
      const flashes = $('.flashes', doc);
      const page = $('.page');
      if (flashes) page.before(document.importNode(flashes, true));
      document.title = doc.title;
      if (res.redirected) history.replaceState(null, '', res.url);
      page.replaceChildren(...[...next.childNodes].map((n) => document.importNode(n, true)));
      reviveScripts(page);
      enhancePage(page);
      $('.result', page)?.scrollIntoView({ block: 'nearest' });
    } catch (err) {
      console.error(err);
      // The request may have reached the server, so it is not sent again: tell the user instead.
      hidden.forEach((r) => (r.hidden = false));
      busyButtons(form).forEach((b) => (b.disabled = false));
      sk.setAttribute('aria-busy', 'false');
      sk.replaceChildren(Object.assign(document.createElement('p'), { textContent: 'Gagal memproses. Cek koneksi atau log server, lalu coba lagi.' }));
    }
  });

  // ---------- Menu drawer (phone) ----------
  const menuBtn = $('.menu-btn');
  // On wide screens the same button folds/opens the sidebar (the choice is remembered); on a phone it opens the drawer.
  const wide = window.matchMedia('(min-width: 900px)');
  const isOpen = () => (wide.matches ? document.body.dataset.side !== 'collapsed' : document.body.dataset.nav === 'open');
  const syncMenuBtn = () => {
    menuBtn.setAttribute('aria-expanded', isOpen());
    menuBtn.setAttribute('aria-label', isOpen() ? 'Tutup menu' : 'Buka menu');
  };
  const setNav = (open) => {
    document.body.dataset.nav = open ? 'open' : 'closed';
    syncMenuBtn();
  };
  menuBtn.addEventListener('click', () => {
    if (!wide.matches) return setNav(document.body.dataset.nav !== 'open');
    const collapse = document.body.dataset.side !== 'collapsed';
    if (collapse) document.body.dataset.side = 'collapsed'; else delete document.body.dataset.side;
    try { localStorage.setItem('bimbim.side', collapse ? 'collapsed' : 'open'); } catch { /* ignore */ }
    syncMenuBtn();
  });
  wide.addEventListener('change', syncMenuBtn);
  syncMenuBtn();
  $('[data-nav-close]').addEventListener('click', () => setNav(false));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setNav(false); });

  // ---------- Recently used ----------
  const currentKey = document.body.dataset.toolKey;
  if (currentKey) store.set(RECENT, [currentKey, ...store.get(RECENT).filter((k) => k !== currentKey)].slice(0, 6));

  // ---------- Favorites ----------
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

  // The "Favorit" / "Terakhir dipakai" rows on the home page: cards are copied from the main grid.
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

  // ---------- Search palette (Ctrl/Cmd+K) ----------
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
  // ---------- Dropzone: upgrades every <input type="file"> ----------
  // Without JS the native input still works. Add data-native to skip this upgrade.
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
        const controls = [];
        if (multiple && files.length > 1) {
          [['up', '▲', 'Naikkan', -1], ['down', '▼', 'Turunkan', 1]].forEach(([dir, glyph, verb, step]) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'dz-move';
            b.dataset.dir = dir;
            b.setAttribute('aria-label', `${verb} ${f.name}`);
            b.textContent = glyph;
            b.disabled = i + step < 0 || i + step >= files.length;
            b.addEventListener('click', () => {
              const j = i + step;
              [files[i], files[j]] = [files[j], files[i]];
              commit();
              // focus stays on the same button at its new position (or on its counterpart when it is at the end)
              const row = list.children[j];
              (row.querySelector(`.dz-move[data-dir="${dir}"]:not(:disabled)`) || row.querySelector('.dz-move:not(:disabled)'))?.focus();
            });
            controls.push(b);
          });
        }
        li.append(thumb, name, size, ...controls, rm);
        return li;
      }));
      zone.classList.toggle('has-files', files.length > 0);
    };

    // preventDefault so the wrapping <label> does not open the dialog twice
    zone.addEventListener('click', (e) => { if (e.target !== input) { e.preventDefault(); input.click(); } });
    zone.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    input.addEventListener('change', () => { if (!syncing) add(input.files); });
    ['dragenter', 'dragover'].forEach((t) => zone.addEventListener(t, (e) => { e.preventDefault(); zone.classList.add('is-over'); }));
    ['dragleave', 'drop'].forEach((t) => zone.addEventListener(t, () => zone.classList.remove('is-over')));
    zone.addEventListener('drop', (e) => { e.preventDefault(); add(e.dataTransfer.files); });
  }


  // A file dropped outside the dropzone would open that file and discard the form, so it is blocked.
  ['dragover', 'drop'].forEach((t) => window.addEventListener(t, (e) => { if (e.dataTransfer && [...e.dataTransfer.types].includes('Files')) e.preventDefault(); }));
  // ---------- Form with data-swap: mode (Convert|Compress), sent via fetch, result swapped in place ----------
  // Sent via fetch so the original File stays in the browser for the before/after slider.
  let cmpUrls = [];
  const stemOf = (n) => n.replace(/\.[^.]+$/, '');
  const extOf = (n) => (n.match(/\.([^.]+)$/) || [, ''])[1].toLowerCase();

  function enhanceCompare(result, form) {
    cmpUrls.forEach(URL.revokeObjectURL);
    cmpUrls = [];
    const files = [...($('input[type="file"]', form)?.files || [])].filter((f) => f.type.startsWith('image/'));
    let any = false;
    $$('.thumb', result).forEach((t) => {
      const after = $('img', t);
      const name = $('.thumb-name', t)?.textContent || '';
      const orig = files.find((f) => stemOf(f.name) === stemOf(name) && extOf(f.name) === extOf(name)) || files.find((f) => stemOf(f.name) === stemOf(name));
      if (!after || !orig) return;
      const url = URL.createObjectURL(orig);
      cmpUrls.push(url);
      const box = document.createElement('div');
      box.className = 'compare';
      box.innerHTML = '<img class="cmp-after" alt=""><img class="cmp-before" alt=""><span class="cmp-handle"></span><span class="cmp-label cmp-l">Sebelum</span><span class="cmp-label cmp-r">Sesudah</span><input type="range" min="0" max="100" value="50" aria-label="Geser untuk membandingkan sebelum dan sesudah">';
      $('.cmp-after', box).src = after.src;
      $('.cmp-before', box).src = url;
      const range = $('input', box);
      range.addEventListener('input', () => box.style.setProperty('--pos', `${range.value}%`));
      const sizes = document.createElement('span');
      sizes.className = 'cmp-sizes';
      sizes.textContent = `${fmtSize(orig.size)} → ${t.dataset.size || '?'}`;
      after.closest('a').replaceWith(box);
      box.after(sizes);
      any = true;
    });
    $('.thumb-grid', result)?.classList.toggle('has-compare', any);
  }

  $$('form[data-swap]').forEach((form) => {
    const fmt = $('#target_format', form);
    const applyMode = (mode, push) => {
      form.dataset.mode = mode;
      $$('[data-mode-only]', form).forEach((el) => {
        const off = el.dataset.modeOnly !== mode;
        el.hidden = off;
        if (el.tagName === 'OPTION') el.disabled = off;
      });
      if (fmt) fmt.value = mode === 'compress' ? 'keep' : (fmt.value === 'keep' ? 'jpg' : fmt.value);
      const title = form.dataset[`title${mode === 'compress' ? 'Compress' : 'Convert'}`];
      const h1 = $('.page-head h1');
      if (h1 && title) h1.textContent = title;
      const crumb = $('[data-crumb-current]');
      if (crumb && title) crumb.textContent = title;
      if (title) document.title = title;
      const btn = $('[data-submit-label]', form);
      if (btn) btn.textContent = form.dataset[`submit${mode === 'compress' ? 'Compress' : 'Convert'}`];
      const search = mode === 'compress' ? '?mode=compress' : '';
      $$('.nav a').forEach((a) => {
        const u = new URL(a.href);
        if (u.pathname !== location.pathname) return;
        if (u.search === search) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
      });
      if (push) history.replaceState(null, '', location.pathname + search);
    };
    $$('input[name="mode"]', form).forEach((r) => r.addEventListener('change', () => r.checked && applyMode(r.value, true)));

    const q = $('#quality', form), qOut = $('#quality-out', form);
    if (q && qOut) q.addEventListener('input', () => (qOut.textContent = q.value));

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const body = new FormData(form, e.submitter);
      $('.page > .result')?.remove();
      busyButtons(form).forEach((b) => (b.disabled = true));
      const sk = showSkeleton(form);
      try {
        const res = await fetch(form.getAttribute('action') || location.href, { method: 'POST', body });
        const doc = new DOMParser().parseFromString(await res.text(), 'text/html');
        $('.flashes')?.remove();
        const flashes = $('.flashes', doc);
        const page = $('.page');
        if (flashes) page.before(document.importNode(flashes, true));
        const result = $('.page > .result', doc);
        sk.remove();
        if (result) {
          const node = document.importNode(result, true);
          page.append(node);
          enhanceCompare(node, form);
          node.scrollIntoView({ block: 'nearest' });
        }
      } catch (err) {
        console.error(err);
        sk.setAttribute('aria-busy', 'false');
        sk.replaceChildren(Object.assign(document.createElement('p'), { textContent: 'Gagal memproses. Cek koneksi atau log server, lalu coba lagi.' }));
      } finally {
        busyButtons(form).forEach((b) => (b.disabled = false));
      }
    });
  });
  // ---------- Home: drop a file, get a tool suggestion (the file is not carried to the destination page) ----------
  const drop = $('[data-quick-drop]');
  if (drop) {
    const out = $('[data-quick-suggest]');
    const keysFor = (f) => {
      const n = f.name.toLowerCase();
      if (f.type === 'application/pdf' || n.endsWith('.pdf')) return ['pdf-merge', 'pdf-split', 'pdf-to-images', 'pdf-to-word', 'pdf-text', 'pdf-info', 'pdf-rotate'];
      if (n.endsWith('.webm')) return ['webm-mp4', 'video-convert'];
      if (f.type.startsWith('video/')) return ['video-convert'];
      if (f.type.startsWith('image/')) return ['image-compress', 'image-convert', 'images-to-pdf', 'remove-bg', 'ocr'];
      if (n.endsWith('.csv')) return ['csv-merge'];
      if (n.endsWith('.md')) return ['markdown-to-pdf'];
      return [];
    };
    const suggest = (files) => {
      const list = [...files];
      if (!list.length) return;
      const keys = [...new Set(list.flatMap(keysFor))];
      const found = keys.map((k) => tools.find((t) => t.key === k)).filter(Boolean);
      out.replaceChildren();
      const msg = document.createElement('p');
      msg.textContent = found.length
        ? `Untuk ${list.length} file ini, coba (pilih ulang file di halaman tujuan):`
        : 'Belum ada tool untuk tipe file ini. Coba cari lewat kotak pencarian.';
      out.append(msg);
      found.forEach((t) => {
        const a = document.createElement('a');
        a.href = t.url;
        a.textContent = t.title;
        out.append(a);
      });
      out.hidden = false;
    };
    const picker = $('input', drop);
    drop.addEventListener('click', () => picker.click());
    drop.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); picker.click(); } });
    picker.addEventListener('change', () => suggest(picker.files));
    ['dragenter', 'dragover'].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add('is-over'); }));
    ['dragleave', 'drop'].forEach((t) => drop.addEventListener(t, () => drop.classList.remove('is-over')));
    drop.addEventListener('drop', (e) => { e.preventDefault(); suggest(e.dataTransfer.files); });
  }
  // ---------- A build runs in the background: the sidebar dot goes away once it has finished ----------
  const runDot = $('.run-dot');
  if (runDot) {
    const timer = setInterval(async () => {
      try {
        const res = await fetch(runDot.dataset.statusUrl);
        const st = res.ok ? await res.json() : null;
        if (!st || st.finished) { runDot.remove(); clearInterval(timer); }
      } catch { /* server unreachable for a moment: keep the dot and try again */ }
    }, 5000);
  }
  // ---------- Heavy parts load after the page opens: <div data-lazy-src="/url"> is replaced by an HTML fragment ----------
  function loadLazy(root) {
    $$('[data-lazy-src][aria-busy="true"]', root).forEach(async (box) => {
      try {
        const res = await fetch(box.dataset.lazySrc, { headers: { Accept: 'text/html' } });
        if (!res.ok) throw new Error(res.status);
        box.innerHTML = await res.text();
      } catch {
        box.innerHTML = '<p>Gagal memuat bagian ini. Muat ulang halaman untuk mencoba lagi.</p>';
      } finally {
        box.setAttribute('aria-busy', 'false');
      }
    });
  }
  enhancePage(document);
})();
