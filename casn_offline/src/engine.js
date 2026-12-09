/* Mesin filter Formasi CASN di JavaScript: terjemahan setia dari tools/casn_formasi.py.
 * Kontraknya sama (kolom, operator, facet, grup) supaya hasil identik; ubah keduanya bersamaan.
 * Jalan di browser (window.CasnEngine) dan di Node (require) untuk uji paritas.
 * shortcut: perbandingan string pakai < dan > (bukan localeCompare) agar urutannya sama dengan Python. */
(function (root) {
  'use strict';

  const LIST_SEP = ' | ';

  const COLUMNS = [
    { key: 'nama_event', label: 'Event', type: 'text', facet: true },
    { key: 'instansi', label: 'Instansi', type: 'text', facet: true },
    { key: 'jenis_pengadaan', label: 'Jenis pengadaan', type: 'text', facet: true },
    { key: 'jenis_formasi', label: 'Jenis formasi', type: 'text', facet: true },
    { key: 'jabatan_kode', label: 'Kode jabatan', type: 'text' },
    { key: 'nama_jabatan', label: 'Jabatan', type: 'text', facet: true },
    { key: 'group_pendidikan', label: 'Jenjang pendidikan', type: 'list', facet: true },
    { key: 'nama_pendidikan', label: 'Program studi', type: 'list', facet: true },
    { key: 'wilayah', label: 'Wilayah (Kab./Kota/Prov.)', type: 'text', facet: true, derived: true },
    { key: 'unit_kerja', label: 'Unit kerja', type: 'list', facet: true, derived: true },
    { key: 'lokasi_formasi', label: 'Lokasi (teks bebas)', type: 'list' },
    { key: 'jumlah', label: 'Kuota', type: 'number' },
    { key: 'usia_min', label: 'Usia min', type: 'number' },
    { key: 'usia_max', label: 'Usia maks', type: 'number' },
    { key: 'penghasilan_min', label: 'Gaji min', type: 'number' },
    { key: 'penghasilan_max', label: 'Gaji maks', type: 'number' },
    { key: 'is_disabilitas', label: 'Disabilitas', type: 'flag' },
    { key: 'is_butuh_str', label: 'Butuh STR', type: 'flag' },
    { key: 'jobdesc', label: 'Uraian tugas', type: 'text' },
    { key: 'persyaratan', label: 'Persyaratan dokumen', type: 'objects' },
  ];
  const COLUMN_BY_KEY = Object.fromEntries(COLUMNS.map((c) => [c.key, c]));

  const OPERATORS = {
    text: [['contains', 'mengandung kata', 1], ['not_contains', 'tidak mengandung kata', 1], ['eq', 'sama persis dengan', 1],
      ['startswith', 'diawali', 1], ['in', 'adalah', 1], ['not_in', 'bukan', 1],
      ['empty', 'kosong', 0], ['filled', 'terisi', 0]],
    number: [['eq', '=', 1], ['gt', '>', 1], ['gte', '≥', 1], ['lt', '<', 1], ['lte', '≤', 1],
      ['between', 'antara', 2], ['empty', 'kosong', 0], ['filled', 'terisi', 0]],
    list: [['has_any', 'mengandung kata (salah satu)', 1], ['has_all', 'mengandung kata (semua)', 1],
      ['has_none', 'tidak mengandung kata', 1], ['is_any', 'adalah', 1],
      ['is_all', 'mencakup semua', 1], ['is_none', 'tanpa', 1],
      ['empty', 'kosong', 0], ['filled', 'terisi', 0]],
    flag: [['yes', 'ya', 0], ['no', 'tidak', 0], ['empty', 'tidak diketahui', 0]],
    objects: [['contains', 'mengandung teks', 1], ['not_contains', 'tidak mengandung teks', 1],
      ['count_gte', 'jumlah syarat ≥', 1], ['count_lte', 'jumlah syarat ≤', 1]],
  };
  const DROPDOWN_OPS = {
    text: [['in', 'adalah', 1], ['not_in', 'bukan', 1]],
    list: [['is_any', 'adalah', 1], ['is_all', 'mencakup semua', 1], ['is_none', 'tanpa', 1]],
  };
  const PICK_OPS = new Set(['in', 'not_in', 'is_any', 'is_all', 'is_none']);

  function operatorsFor(col) {
    const base = OPERATORS[col.type];
    if (!col.facet) return base;
    const drop = DROPDOWN_OPS[col.type];
    const codes = new Set(drop.map((d) => d[0]));
    return drop.concat(base.filter((op) => !codes.has(op[0])));
  }

  const arity = (col) => Object.fromEntries(operatorsFor(col).map(([op, , n]) => [op, n]));
  const blank = (v) => v === undefined || v === null || v === '' || (Array.isArray(v) && v.length === 0);
  const split = (s) => String(s).trim().split(/\s+/).filter(Boolean);
  const clean = (t) => (globalThis.CASN_X && CASN_X.strip ? String(t).replace(CASN_X.strip, '') : String(t)); // kait opsional
  const norm = (t) => split(clean(t)).join(' ').toLowerCase();
  const items = (v) => (v ? v.split(LIST_SEP).map(norm) : []);

  function num(text) {
    const s = String(text).trim().replace(',', '.');
    if (!/^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(s)) throw new Error('bukan angka');
    return parseFloat(s);
  }

  // Teks tanpa tag HTML (BKN menyisipkan <b> di nama persyaratan), spasi dirapikan. Untuk pencarian dan ekspor.
  const CTRL = /[\x00-\x08\x0e-\x1f\x7f]/g; // sisa karakter kontrol dari sumber (\x02 di jobdesc, \x7f di lokasi)
  const plain = (s) => String(s ?? '').replace(CTRL, '').replace(/<\/?[a-zA-Z][^>]*>/g, '').trim().replace(/\s+/g, ' ');
  // Uraian tugas: buang karakter kontrol, rapikan spasi/tab per baris, baris baru dipertahankan.
  const cleanLines = (s) => s.replace(CTRL, '').replace(/\r\n?/g, '\n').split('\n').map((l) => split(l).join(' ')).join('\n').trim();

  // Teks yang bisa dicari pada satu sel: string, atau nama tiap syarat untuk kolom objects.
  function texts(v) {
    if (Array.isArray(v)) return v.map((p) => clean(plain(p && p.nama)).toLowerCase());
    return v === null || v === undefined || v === '' ? [] : [String(v).toLowerCase()];
  }

  // (kolom, operator, nilai) -> fungsi baris -> bool. Melempar Error bila nilai angka tidak valid.
  function compile(col, op, values) {
    const key = col.key;
    const low = values.filter((v) => String(v).trim()).map(norm);
    if (op === 'empty') return (r) => blank(r[key]);
    if (op === 'filled') return (r) => !blank(r[key]);

    if (col.type === 'text') {
      const text = (r) => (r[key] === undefined || r[key] === null || r[key] === '' ? null : norm(r[key]));
      const tests = {
        contains: (s) => s !== null && low.some((v) => s.includes(v)),
        not_contains: (s) => s === null || !low.some((v) => s.includes(v)),
        eq: (s) => s !== null && s === low[0],
        startswith: (s) => s !== null && low.some((v) => s.startsWith(v)),
        in: (s) => s !== null && low.includes(s),
        not_in: (s) => s === null || !low.includes(s),
      };
      const test = tests[op];
      return (r) => test(text(r));
    }

    if (col.type === 'number') {
      const nums = values.filter((v) => String(v).trim()).map(num);
      const a = nums[0];
      const lo = Math.min(...nums.slice(0, 2));
      const hi = Math.max(...nums.slice(0, 2));
      const tests = { eq: (n) => n === a, gt: (n) => n > a, gte: (n) => n >= a, lt: (n) => n < a, lte: (n) => n <= a,
        between: (n) => lo <= n && n <= hi };
      const test = tests[op];
      return (r) => r[key] !== undefined && r[key] !== null && test(r[key]);
    }

    if (col.type === 'list') {
      const has = (r, v, exact) => items(r[key]).some((i) => (exact ? i === v : i.includes(v)));
      if (op === 'has_any') return (r) => low.some((v) => has(r, v, false));
      if (op === 'is_any') return (r) => low.some((v) => has(r, v, true));
      if (op === 'has_all') return (r) => low.every((v) => has(r, v, false));
      if (op === 'is_all') return (r) => low.every((v) => has(r, v, true));
      if (op === 'is_none') return (r) => !low.some((v) => has(r, v, true));
      return (r) => !low.some((v) => has(r, v, false)); // has_none
    }

    if (col.type === 'flag') {
      const want = { yes: '1', no: '0' }[op];
      return want ? (r) => r[key] === want : (r) => r[key] === undefined || r[key] === null;
    }

    // objects: persyaratan
    if (op === 'count_gte' || op === 'count_lte') {
      const n = num(values[0]);
      const len = (r) => (r[key] || []).length;
      return op === 'count_gte' ? (r) => len(r) >= n : (r) => len(r) <= n;
    }
    const found = (r) => texts(r[key]).some((t) => low.some((v) => t.includes(v)));
    return op === 'contains' ? found : (r) => !found(r);
  }

  // Baris filter dari query: r0_f=kolom, r0_o=operator, r0_v=nilai (boleh berulang). `args` = URLSearchParams.
  function parseFilters(args) {
    const idx = new Set();
    for (const k of args.keys()) {
      const m = /^r(\d+)_(?:.*_)?[fov]$/.exec(k);
      if (m) idx.add(parseInt(m[1], 10));
    }
    const filters = [], warnings = [];
    for (const i of [...idx].sort((a, b) => a - b)) {
      const field = args.get(`r${i}_f`) || '', op = args.get(`r${i}_o`) || '';
      let values = args.getAll(`r${i}_v`).filter((v) => v.trim());
      if (!field && !op && !values.length) continue;
      const col = COLUMN_BY_KEY[field];
      if (!col || !Object.prototype.hasOwnProperty.call(arity(col), op)) {
        warnings.push(`Filter #${i + 1} diabaikan: kolom/operator tidak dikenal.`);
        continue;
      }
      const need = arity(col)[op];
      if (values.length < need) continue; // baris belum lengkap: bukan kesalahan
      if (need === 2) values = values.slice(0, 2);
      else if (need === 0) values = [];
      try { compile(col, op, values); } catch (e) {
        warnings.push(`Filter #${i + 1} diabaikan: nilai harus berupa angka.`);
        continue;
      }
      filters.push({ field, op, values, idx: i }); // idx: baris query asal, untuk tombol hapus chip
    }
    return { filters, warnings };
  }

  // Satu kalimat pendek untuk chip filter aktif, mis. 'Instansi adalah Kemenkeu, BPK'.
  function describeFilter(f) {
    const col = COLUMN_BY_KEY[f.field];
    const label = operatorsFor(col).find((o) => o[0] === f.op)[1];
    return [col.label.split(' (')[0], label, f.values.join(', ')].join(' ').trim();
  }

  const PAGE_SIZES = [25, 50, 100, 200];
  const SEARCH_KEYS = ['nama_jabatan', 'instansi', 'lokasi_formasi', 'nama_pendidikan'];
  const EXCLUDE_KEYS = ['nama_jabatan', 'instansi', 'lokasi_formasi'];
  const joined = (r, keys) => keys.map((k) => r[k] || '').join(' ').toLowerCase();

  function searchRows(rows, q, exclude = '') {
    const words = [], banned = split(norm(exclude.replace(/,/g, ' ')));
    for (const w of split(norm(q))) (w.startsWith('-') && w.length > 1 ? banned.push(w.slice(1)) : words.push(w));
    if (!words.length && !banned.length) return rows;
    return rows.filter((r) => {
      if (banned.length) {
        const low = joined(r, EXCLUDE_KEYS);
        if (banned.some((w) => low.includes(w))) return false;
      }
      const blob = joined(r, SEARCH_KEYS);
      return words.every((w) => blob.includes(w));
    });
  }

  function applyFilters(rows, filters) {
    const tests = filters.map((f) => compile(COLUMN_BY_KEY[f.field], f.op, f.values));
    return rows.filter((r) => tests.every((t) => t(r)));
  }

  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  function sortRows(rows, key, desc = false) {
    const col = COLUMN_BY_KEY[key];
    if (!col || col.type === 'objects') return rows;
    const present = rows.filter((r) => !blank(r[key]));
    const missing = rows.filter((r) => blank(r[key]));
    const k = col.type === 'number' ? (r) => r[key] : (r) => String(r[key]).toLowerCase();
    present.sort((a, b) => (desc ? -cmp(k(a), k(b)) : cmp(k(a), k(b)))); // sort stabil, seperti sorted() Python
    return present.concat(missing); // kosong selalu di akhir
  }

  const summary = (rows) => ({ count: rows.length, quota: rows.reduce((s, r) => s + (r.jumlah || 0), 0) });

  // Pengelompok tambahan untuk chip di dropdown: jenjang prodi, atau tingkat unit kerja.
  function facetMeta(key, item, depth) {
    if (key === 'nama_pendidikan') return item.split(' ')[0];
    return key === 'unit_kerja' ? depth + 1 : null;
  }

  // key -> [[nilai, jumlah, grup], ...], terbanyak dulu. Tiap kolom dihitung dari baris yang lolos semua filter
  // KECUALI filter kolom itu sendiri; nilai yang sedang dipilih ikut walau jumlahnya 0.
  function facets(rows, filters = []) {
    const tests = filters.map((f) => [f.field, compile(COLUMN_BY_KEY[f.field], f.op, f.values)]);
    const picked = {};
    for (const f of filters) {
      if (!PICK_OPS.has(f.op)) continue;
      if (!picked[f.field]) picked[f.field] = new Set();
      f.values.forEach((v) => picked[f.field].add(norm(v)));
    }
    // Tiap baris diuji sekali. Baris yang lolos semua filter masuk ke semua kolom; baris yang gagal hanya pada
    // filter satu kolom itu masuk ke kolom tersebut saja; selain itu tidak masuk kolom mana pun.
    const passing = tests.length ? [] : rows, failOnly = {};
    if (tests.length) for (const r of rows) {
      let only = null, multi = false;
      for (const [field, t] of tests) {
        if (t(r)) continue;
        if (only === null) only = field; else if (only !== field) { multi = true; break; }
      }
      if (multi) continue;
      if (only === null) passing.push(r); else (failOnly[only] = failOnly[only] || []).push(r);
    }
    const out = {};
    for (const col of COLUMNS) {
      if (!col.facet) continue;
      const key = col.key;
      const counts = new Map(), meta = new Map();
      for (const pool of [passing, failOnly[key] || []]) for (const r of pool) {
        const v = r[key];
        if (!v) continue;
        (col.type === 'list' ? v.split(LIST_SEP) : [v]).forEach((item, depth) => {
          counts.set(item, (counts.get(item) || 0) + 1);
          const m = facetMeta(key, item, depth);
          if (m !== null && (!meta.has(item) || (key === 'unit_kerja' && m < meta.get(item)))) meta.set(item, m);
        });
      }
      const known = new Set([...counts.keys()].map(norm));
      for (const want of picked[key] || []) if (!known.has(want)) counts.set(want, 0); // pilihan aktif tanpa baris
      out[key] = [...counts.entries()]
        .sort((a, b) => b[1] - a[1] || cmp(a[0], b[0]))
        .map(([k, n]) => [k, n, meta.has(k) ? meta.get(k) : null]);
    }
    return out;
  }

  // Chip penyaring untuk dropdown besar: jenjang untuk program studi, tingkat untuk unit kerja.
  function facetGroups(facetMap) {
    const out = {};
    for (const [key, label] of [['nama_pendidikan', 'Jenjang'], ['unit_kerja', 'Tingkat']]) {
      const tally = new Map();
      for (const [, n, g] of facetMap[key] || []) if (g !== null) tally.set(g, (tally.get(g) || 0) + n);
      const keys = [...tally.keys()];
      keys.sort(key === 'nama_pendidikan' ? (a, b) => tally.get(b) - tally.get(a) || cmp(String(a), String(b)) : cmp);
      out[key] = { label, values: keys };
    }
    return out;
  }

  // ------------------------------------------------------------ group
  const GROUPABLE = [['instansi', 'Instansi'], ['nama_jabatan', 'Jabatan'], ['jenis_pengadaan', 'Jenis pengadaan'],
    ['jenis_formasi', 'Jenis formasi'], ['nama_event', 'Event'], ['group_pendidikan', 'Jenjang pendidikan'],
    ['wilayah', 'Wilayah'], ['unit_induk', 'Unit kerja (induk)'], ['nama_pendidikan', 'Program studi']];
  const GROUP_LABELS = Object.fromEntries(GROUPABLE);
  const EMPTY_GROUP = '(kosong)';
  const SAMPLE_SIZE = 10;

  function groupLabels(key, row) {
    let found;
    if (key === 'unit_induk') {
      const v = row.unit_kerja;
      found = v ? [v.split(LIST_SEP)[0]] : [];
    } else {
      const v = row[key];
      found = v ? (COLUMN_BY_KEY[key].type === 'list' ? v.split(LIST_SEP) : [v]) : [];
    }
    return found.length ? found : [EMPTY_GROUP];
  }

  // [{label, count, quota, sample}], terbesar menurut kuota dulu. Kolom daftar memasukkan satu formasi ke tiap kelompoknya.
  function groupRows(rows, key) {
    const buckets = new Map();
    for (const r of rows) for (const label of groupLabels(key, r)) {
      if (!buckets.has(label)) buckets.set(label, []);
      buckets.get(label).push(r);
    }
    const groups = [...buckets].map(([label, rs]) => ({
      label, count: rs.length, quota: rs.reduce((s, r) => s + (r.jumlah || 0), 0),
      sample: rs.slice().sort((a, b) => (b.jumlah || 0) - (a.jumlah || 0)).slice(0, SAMPLE_SIZE),
    }));
    return sortGroups(groups, 'quota', true);
  }

  function sortGroups(groups, by = 'quota', desc = true) {
    const lab = (g) => g.label.toLowerCase();
    const c = by === 'label' ? (a, b) => cmp(lab(a), lab(b)) : (a, b) => cmp(a[by], b[by]) || cmp(lab(a), lab(b));
    const ordered = groups.slice().sort((a, b) => (desc ? -c(a, b) : c(a, b)));
    return ordered.filter((g) => g.label !== EMPTY_GROUP).concat(ordered.filter((g) => g.label === EMPTY_GROUP));
  }

  // Baris filter yang membuka isi satu kelompok (tautan "Lihat semua").
  function drilldownFilter(key, label) {
    const field = key === 'unit_induk' ? 'unit_kerja' : key;
    if (label === EMPTY_GROUP) return { field, op: 'empty', values: [] };
    return { field, op: COLUMN_BY_KEY[field].type === 'list' ? 'is_any' : 'in', values: [label] };
  }

  // Rapikan lokasi dan pecah jadi wilayah (Kab./Kota/Prov./Regional) vs unit_kerja (jalur ' | '). Hanya di memori.
  const GEO = /^(Kab\.|Kota|Prov\.|Regional )/;
  function enrich(rows) {
    for (const r of rows) {
      if (r.jobdesc) r.jobdesc = cleanLines(r.jobdesc);
      let loc = r.lokasi_formasi;
      if (loc) {
        loc = loc.replace(CTRL, '').split('|').map((p) => split(p).join(' ')).join(LIST_SEP);
        r.lokasi_formasi = loc;
      }
      const geo = !!(loc && GEO.test(loc));
      r.wilayah = geo ? loc : null;
      r.unit_kerja = geo || !loc ? null : loc;
    }
    return rows;
  }

  const api = { LIST_SEP, COLUMNS, COLUMN_BY_KEY, OPERATORS, DROPDOWN_OPS, PICK_OPS, PAGE_SIZES, GROUPABLE, GROUP_LABELS,
    EMPTY_GROUP, operatorsFor, parseFilters, describeFilter, searchRows, applyFilters, sortRows, summary, facets,
    facetGroups, groupRows, sortGroups, drilldownFilter, enrich, plain };
  root.CasnEngine = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
