/* Perekat versi HTML mandiri: muat data tertanam, hitung tampilan (padanan casn_formasi_page di app.py),
 * render lewat CasnRender, lalu jalankan casnInit() dari static/casn_filter.js. State ada di location.hash
 * (skema query sama dengan Flask). Bintang/catatan di localStorage. */
(() => {
  'use strict';
  const E = window.CasnEngine, R = window.CasnRender;
  const app = document.getElementById('app');

  // Disalin dari app.py (CASN_KEY_FILTERS, CASN_SORTS); ubah keduanya bersamaan.
  const KEY_FILTERS = [
    { id: 'jenis', label: 'Jenis pengadaan', kind: 'pick', field: 'jenis_pengadaan', op: 'in', op_not: 'not_in' },
    { id: 'instansi', label: 'Instansi', kind: 'pick', field: 'instansi', op: 'in', op_not: 'not_in' },
    { id: 'jabatan', label: 'Jabatan', kind: 'pick', field: 'nama_jabatan', op: 'in', op_not: 'not_in' },
    { id: 'prodi', label: 'Program studi', kind: 'pick', field: 'nama_pendidikan', op: 'is_any', op_not: 'is_none' },
    { id: 'wilayah', label: 'Wilayah', kind: 'pick', field: 'wilayah', op: 'in', op_not: 'not_in', more: true },
    { id: 'unit', label: 'Unit kerja', kind: 'pick', field: 'unit_kerja', op: 'is_any', op_not: 'is_none', more: true },
    { id: 'kuota', label: 'Kuota minimal', kind: 'number', field: 'jumlah', op: 'gte', more: true },
    { id: 'usia', label: 'Usia saya', kind: 'age' },
  ];
  const SORTS = [['jumlah:desc', 'Kuota terbesar'], ['jumlah:asc', 'Kuota terkecil'], ['penghasilan_max:desc', 'Gaji tertinggi'],
    ['usia_max:desc', 'Batas usia tertinggi'], ['instansi:asc', 'Instansi A–Z'], ['nama_jabatan:asc', 'Jabatan A–Z']];
  const PAGE_SIZE = 50;

  let data = null;
  let byId = new Map();

  // ------------------------------------------------------------------ penyimpanan lokal
  const MARKS = 'bimbim.casn.marks';
  const loadMarks = () => { try { return JSON.parse(localStorage.getItem(MARKS)) || {}; } catch (e) { return {}; } };
  const saveMarks = (m) => { try { localStorage.setItem(MARKS, JSON.stringify(m)); } catch (e) { /* penyimpanan dinonaktifkan: bintang hanya sementara */ } };

  // casn_filter.js memanggil POST /casn-formasi/mark; di sini dijawab dari localStorage dengan bentuk balasan yang sama.
  const realFetch = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = (url, opts = {}) => {
    if (!String(url).endsWith('/casn-formasi/mark')) return realFetch(url, opts);
    const reply = (obj, status = 200) => Promise.resolve(new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } }));
    let body = {};
    try { body = JSON.parse(opts.body); } catch (e) { /* kosong */ }
    const id = String(body.id ?? '');
    if (!byId.has(id)) return reply({ error: 'Formasi tidak dikenal.' }, 404);
    const marks = loadMarks();
    const cur = marks[id] || { starred: false, note: '' };
    if (typeof body.starred === 'boolean') cur.starred = body.starred;
    if (typeof body.note === 'string') cur.note = body.note.trim().slice(0, 500);
    if (cur.starred || cur.note) marks[id] = cur; else delete marks[id];
    saveMarks(marks);
    return reply({ mark: marks[id] || { starred: false, note: '' }, total: Object.values(marks).filter((m) => m.starred).length });
  };

  // ------------------------------------------------------------------ tampilan
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
  const fmtDate = (iso) => { const d = new Date(iso); return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`; };
  function ageLabel(iso) {
    const secs = Math.floor((Date.now() - Date.parse(iso)) / 1000);
    if (secs < 60) return 'baru saja';
    for (const [unit, size] of [['hari', 86400], ['jam', 3600], ['menit', 60]]) if (secs >= size) return `${Math.floor(secs / size)} ${unit} lalu`;
    return '';
  }

  function viewArgs(p) {
    const { filters, warnings } = E.parseFilters(p);
    let sort = p.get('sort') || '', desc = p.get('dir') === 'desc';
    const order = p.get('order') || '';
    const orderOk = SORTS.some(([v]) => v === order);
    if (orderOk) { const [k, d] = order.split(':'); sort = k; desc = d === 'desc'; }
    else if (order === '-') { sort = ''; desc = false; }
    const gs = p.get('gsort') || '';
    const gsort = ['label', 'count', 'quota'].includes(gs) ? gs : 'quota';
    const per = parseInt(p.get('per'), 10);
    const group = p.get('group') || '';
    return {
      filters, warnings, sort: Object.prototype.hasOwnProperty.call(E.COLUMN_BY_KEY, sort) ? sort : '', desc, order: orderOk ? order : '',
      q: (p.get('q') || '').trim().slice(0, 100), x: (p.get('x') || '').trim().slice(0, 100), starred: p.get('starred') === '1',
      per: E.PAGE_SIZES.includes(per) ? per : PAGE_SIZE, group: Object.prototype.hasOwnProperty.call(E.GROUP_LABELS, group) ? group : '', gsort,
      gdesc: (p.get('gdir') || (gsort === 'label' ? 'asc' : 'desc')) !== 'asc',
    };
  }

  function currentRows(p) {
    const view = viewArgs(p);
    let rows = E.searchRows(E.applyFilters(data.rows, view.filters), view.q, view.x);
    if (view.starred) { const m = loadMarks(); rows = rows.filter((r) => (m[String(r.id)] || {}).starred); }
    if (view.sort) rows = E.sortRows(rows, view.sort, view.desc);
    return { rows, view };
  }

  const makeQs = (p) => (over) => {
    const out = new URLSearchParams();
    for (const [k, v] of p) if (!(k in over)) out.append(k, v);
    for (const [k, v] of Object.entries(over)) if (v !== null && v !== undefined) out.append(k, v);
    return out.toString();
  };

  function makeChips(view, qs) {
    const { filters } = view;
    const chips = [];
    let used = new Set();
    const byField = Object.fromEntries(filters.map((f) => [f.field, f]));
    const a = byField.usia_min, b = byField.usia_max;
    if (a && b && a.op === 'lte' && b.op === 'gte' && a.values[0] === b.values[0]) {
      chips.push({ text: `Usia saya: ${a.values[0]}`, drop: [a.idx, b.idx] });
      used = new Set([a.idx, b.idx]);
    }
    for (const f of filters) if (!used.has(f.idx)) chips.push({ text: E.describeFilter(f), drop: [f.idx], neg: ['not_in', 'is_none'].includes(f.op) });
    const out = chips.map((c) => {
      const drop = { page: null };
      c.drop.forEach((i) => 'fov'.split('').forEach((k) => { drop[`r${i}_${k}`] = null; }));
      return { text: c.text, neg: !!c.neg, url: '?' + qs(drop) };
    });
    if (view.q) out.push({ text: `Cari: ${view.q}`, neg: false, url: '?' + qs({ page: null, q: null }) });
    if (view.x) out.push({ text: `Tanpa kata: ${view.x}`, neg: true, url: '?' + qs({ page: null, x: null }) });
    if (view.starred) out.push({ text: 'Tertandai saja', neg: false, url: '?' + qs({ page: null, starred: null }) });
    return out;
  }

  function build(p) {
    const { rows, view } = currentRows(p);
    const group = view.group;
    const groups = group ? E.sortGroups(E.groupRows(rows, group), view.gsort, view.gdesc) : null;
    const items = group ? groups : rows;
    const per = view.per;
    const pages = Math.max(1, Math.ceil(items.length / per));
    const page = Math.min(Math.max(parseInt(p.get('page'), 10) || 1, 1), pages);
    const qs = makeQs(p);
    const marks = loadMarks();
    const facetMap = E.facets(data.rows, view.filters);
    const shown = items.slice((page - 1) * per, page * per);
    const pairs = [...p];
    return {
      ...view, data, qs, marks, page, pages, groups: group ? shown : null, rows: group ? null : shown,
      summary: E.summary(rows), age: ageLabel(data.fetched_at), fetched: fmtDate(data.fetched_at),
      pageSize: per, pageSizes: E.PAGE_SIZES, sorts: SORTS, totalItems: items.length, unit: group ? 'kelompok' : 'baris',
      groupOptions: E.GROUPABLE, groupLabel: E.GROUP_LABELS[group], groupMulti: ['group_pendidikan', 'nama_pendidikan'].includes(group),
      maxQuota: group ? (Math.max(1, ...groups.map((g) => g.quota))) : 1,
      starTotal: Object.values(marks).filter((m) => m.starred).length,
      chips: makeChips(view, qs),
      pageArgs: pairs.filter(([k]) => k !== 'page'),
      toolbarArgs: pairs.filter(([k]) => !['q', 'per', 'order', 'page', 'starred', 'group'].includes(k)),
      drill: (label) => {
        const d = E.drilldownFilter(group, label);
        const kept = pairs.filter(([k]) => !['group', 'gsort', 'gdir', 'page'].includes(k));
        const n = 1 + Math.max(-1, ...kept.map(([k]) => /^r(\d+)_/.exec(k)).filter(Boolean).map((m) => +m[1]));
        const out = new URLSearchParams(kept);
        out.append(`r${n}_f`, d.field); out.append(`r${n}_o`, d.op);
        d.values.forEach((v) => out.append(`r${n}_v`, v));
        return '?' + out;
      },
      schema: {
        columns: E.COLUMNS.map(({ key, label, type }) => ({ key, label, type })),
        operators: Object.fromEntries(E.COLUMNS.map((c) => [c.key, E.operatorsFor(c)])),
        facets: facetMap, facet_groups: E.facetGroups(facetMap), filters: view.filters, key_filters: KEY_FILTERS, adv_start: 20,
      },
    };
  }

  // ------------------------------------------------------------------ routing (hash)
  const hashQuery = () => location.hash.replace(/^#\??/, '');
  function go(q) {
    if (q === hashQuery()) draw(); else location.hash = q; // hash sama tidak memicu hashchange
  }

  function draw() {
    const p = new URLSearchParams(hashQuery());
    const ctx = build(p);
    const warn = ctx.warnings.length ? `<ul class="flashes" role="alert">${ctx.warnings.map((w) => `<li>${R.esc(w)}</li>`).join('')}</ul>` : '';
    app.innerHTML = warn + R.page(ctx);
    window.casnInit();
    window.scrollTo(0, 0);
  }

  window.casnHooks = {
    manual: true,
    query: hashQuery,
    go,
    href: (q) => `#${q}`,
    shareUrl: (q) => `${location.href.split('#')[0]}${q ? `#${q}` : ''}`,
    reload: draw,
  };

  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[href]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
    const href = a.getAttribute('href');
    if (href.startsWith('?')) {
      e.preventDefault();
      go(href.slice(1));
    }
  });

  // Form GET (filter, pencarian, pager) diubah jadi perpindahan hash; kolom kosong yang tak berarti dibuang dari URL.
  document.addEventListener('submit', (e) => {
    const form = e.target.closest('form');
    if (!form || (form.method || 'get').toLowerCase() !== 'get') return;
    e.preventDefault();
    const p = new URLSearchParams(new FormData(form));
    ['q', 'order', 'x', 'group'].forEach((k) => { if (p.get(k) === '') p.delete(k); });
    go(p.toString());
  });
  window.addEventListener('hashchange', draw);

  // ------------------------------------------------------------------ data: tertanam, atau hasil impor di IndexedDB
  // Data impor (dari panduan "Perbarui data") disimpan di IndexedDB browser ini sebagai gzip, bentuk sama dengan data tertanam.
  const IDB = 'bimbim.casn.data';
  const idb = () => new Promise((ok, fail) => {
    const r = indexedDB.open(IDB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore('kv');
    r.onsuccess = () => ok(r.result);
    r.onerror = () => fail(r.error);
  });
  const idbOp = async (mode, fn) => {
    const db = await idb();
    return new Promise((ok, fail) => {
      const req = fn(db.transaction('kv', mode).objectStore('kv'));
      req.onsuccess = () => ok(req.result);
      req.onerror = () => fail(req.error);
    });
  };
  const gunzip = async (bytes) => JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text());
  const gzip = (text) => new Response(new Blob([text]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  let imported = false;

  async function load() {
    if (typeof DecompressionStream === 'undefined') throw new Error('Browser ini terlalu lama untuk membuka file ini. Pakai Chrome, Edge, Safari 16.4+, atau Firefox 113+.');
    const el = document.getElementById('casn-data');
    let stored = null;
    try { stored = await idbOp('readonly', (s) => s.get('data')); } catch (e) { /* IndexedDB tidak tersedia: pakai data tertanam */ }
    let d;
    if (stored && new Date(stored.fetched_at) > new Date(el.dataset.fetched)) {
      try { d = await gunzip(stored.gz); imported = true; } catch (e) { d = null; }
    }
    if (!d) {
      const bin = atob(el.textContent.trim());
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      d = await gunzip(bytes);
    }
    E.enrich(d.rows);
    return d;
  }

  // ------------------------------------------------------------------ dialog "Perbarui data"
  const dlg = document.getElementById('casn-update');
  const upMsg = document.getElementById('casn-update-msg');
  const upReset = document.getElementById('casn-update-reset');
  const say = (text, bad) => { upMsg.textContent = text; upMsg.style.color = bad ? 'var(--danger, #c0392b)' : ''; };
  const footDate = document.getElementById('casn-foot-date');

  function adopt(d) {
    data = d;
    byId = new Map(d.rows.map((r) => [String(r.id), r]));
    upReset.hidden = !imported;
    if (footDate) footDate.textContent = fmtDate(d.fetched_at);
    draw();
  }

  // Kait opsional untuk menyesuaikan baris impor dengan data tertanam.
  const pad = (rows) => (window.CASN_X && CASN_X.pad ? CASN_X.pad(rows, document.getElementById('casn-data').dataset.v) : rows);

  async function importFile(file) {
    say('Membaca file…');
    let body;
    try { body = JSON.parse(await file.text()); } catch (e) { throw new Error('File bukan JSON yang valid.'); }
    const rows = Array.isArray(body) ? body : body && body.rows;
    if (!Array.isArray(rows) || !rows.length) throw new Error('File tidak berisi daftar formasi.');
    if (!rows.every((r) => r && typeof r === 'object' && r.id)) throw new Error('Bentuk data BKN berubah (ada baris tanpa id), dibatalkan.');
    if (rows.length < data.count * 0.5) {
      throw new Error(`File hanya berisi ${R.numId(rows.length)} formasi padahal data sekarang ${R.numId(data.count)}; kelihatannya tidak lengkap, jadi data lama tidak diubah.`);
    }
    const stamp = new Date(body.fetched_at);
    const fetched = !Number.isNaN(+stamp) && +stamp <= Date.now() + 5 * 60000 ? stamp : new Date();
    pad(rows);
    const rowsJson = JSON.stringify(rows); // mentah, sebelum enrich(): yang disimpan sama bentuknya dengan data tertanam
    E.enrich(rows);
    const before = new Map(data.rows.map((r) => [String(r.id), JSON.stringify(r)]));
    let added = 0, changed = 0;
    for (const r of rows) {
      const old = before.get(String(r.id));
      if (old === undefined) added++; else { if (old !== JSON.stringify(r)) changed++; before.delete(String(r.id)); }
    }
    const diff = { added, removed: before.size, changed, first: false };
    const iso = fetched.toISOString();
    const payload = `{"fetched_at":${JSON.stringify(iso)},"count":${rows.length},"diff":${JSON.stringify(diff)},"rows":${rowsJson}}`;
    let saved = true;
    try { const gz = await gzip(payload); await idbOp('readwrite', (s) => s.put({ fetched_at: iso, gz }, 'data')); } catch (e) { saved = false; }
    imported = saved;
    adopt({ fetched_at: iso, count: rows.length, diff, rows });
    say(`Data diperbarui: ${R.numId(rows.length)} formasi (baru ${R.numId(added)}, hilang ${R.numId(diff.removed)}, berubah ${R.numId(changed)}).` +
      (saved ? '' : ' Browser ini tidak mengizinkan menyimpan data, jadi data baru hanya berlaku sampai halaman ditutup.'));
  }

  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-casn-open-update]')) { say(''); dlg.showModal(); }
    else if (e.target.closest('#casn-update-close')) dlg.close();
    else if (e.target.closest('#casn-update-reset-btn')) idbOp('readwrite', (s) => s.delete('data')).catch(() => {}).then(() => location.reload());
  });
  document.getElementById('casn-update-file').addEventListener('change', (e) => {
    const f = e.target.files[0];
    if (!f) return;
    importFile(f).catch((err) => say(err.message, true)).finally(() => { e.target.value = ''; });
  });

  // ------------------------------------------------------------------ boot
  app.innerHTML = '<p class="hint" role="status">Memuat data formasi…</p>';
  load().then(adopt, (err) => { app.innerHTML = `<ul class="flashes" role="alert"><li>${R.esc(err.message)}</li></ul>`; });
})();
