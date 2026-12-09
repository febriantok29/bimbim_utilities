// Halaman Filter Formasi CASN: filter kunci (dropdown siap pakai) + filter lanjutan (kolom + operator + nilai).
// Keduanya menulis baris filter r{i}_f / r{i}_o / r{i}_v yang sama, semua digabung AND di server.
// casnInit() boleh dipanggil lagi setelah DOM halaman dirender ulang (versi HTML mandiri); listener tingkat
// dokumen/window lama dilepas lewat AbortController. `window.casnHooks` (opsional) menggantikan akses ke URL:
// query() query sekarang, go(q) pindah, href(q) tautan, shareUrl(q) tautan salinan, reload(), manual (jangan auto-jalan).
window.casnInit = () => {
  const H = window.casnHooks || {};
  if (window.casnCtl) window.casnCtl.abort();
  const ctl = (window.casnCtl = new AbortController());
  const on = { signal: ctl.signal };
  const params = () => { const p = new URLSearchParams(H.query ? H.query() : location.search.slice(1)); p.delete('page'); return p; };
  const go = (q) => (H.go ? H.go(q) : (location.href = `${location.pathname}?${q}`));
  const dataEl = document.getElementById('casn-schema');
  const rowsEl = document.getElementById('casn-rows');
  const keysEl = document.getElementById('casn-keys');
  const moreEl = document.getElementById('casn-more-keys');
  const moreBox = document.getElementById('casn-more');
  const form = document.getElementById('casn-form');
  if (!dataEl || !rowsEl || !keysEl || !moreEl || !form) return;

  const S = JSON.parse(dataEl.textContent);
  const cols = Object.fromEntries(S.columns.map((c) => [c.key, c]));
  const PICK_OPS = new Set(['in', 'not_in', 'is_any', 'is_all', 'is_none']);
  let seq = S.adv_start; // indeks 0-19 dipakai filter kunci

  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') n.className = v;
      else if (k === 'list' || k === 'role' || k.startsWith('aria-')) n.setAttribute(k, v);
      else n[k] = v;
    }
    n.append(...kids);
    return n;
  };
  const option = (value, label, selected) => el('option', { value, textContent: label, selected: !!selected });
  const hidden = (name, value) => el('input', { type: 'hidden', name, value });

  // ---------------------------------------------------------------- combobox pilihan
  // Cari + chip jenjang/tingkat, daftar dirender maksimal MAX item. Pilihan disimpan sebagai input
  // hidden r{i}_v, jadi ribuan nilai tidak perlu DOM penuh dan tetap ikut terkirim.
  // Kolom berdaftar panjang (BIG) dibuka di jendela besar; yang pendek tetap terbuka di tempat.
  // `kw` (opsional, hanya filter kunci daftar panjang): teks yang diketik boleh dipakai sebagai kata kunci,
  // ditulis sebagai baris filter kedua di slot r{kw.slot} dengan operator "mengandung kata".
  const MAX = 150;
  // Tetap per kolom, bukan dari panjang daftar: daftar menyusut mengikuti filter lain (facet), tampilan tidak boleh berganti-ganti.
  const BIG = new Set(['instansi', 'nama_jabatan', 'nama_pendidikan', 'wilayah', 'unit_kerja']);
  const norm = (t) => t.trim().replace(/\s+/g, ' ').toLowerCase();

  // Satu jendela bersama; isinya (kotak cari + daftar) dipindahkan dari combo yang sedang dibuka.
  document.getElementById('casn-picker')?.remove();
  const pickTitle = el('h3', { id: 'casn-picker-title' });
  const pickDone = el('button', { type: 'button', textContent: 'Selesai' });
  const pickBody = el('div');
  const picker = el('dialog', { id: 'casn-picker', class: 'casn-dialog casn-picker', 'aria-labelledby': 'casn-picker-title' },
    el('div', { class: 'casn-dialog-head' }, pickTitle, pickDone), pickBody);
  document.body.append(picker);
  let opener = null;
  pickDone.addEventListener('click', () => picker.close());
  picker.addEventListener('click', (e) => { if (e.target === picker) picker.close(); });
  picker.addEventListener('close', () => { if (opener) opener.focus(); });

  function combo(i, key, facet, values, placeholder = 'Pilih nilai…', kw = null) {
    const info = S.facet_groups[key];
    const chips = info && info.values.length > 1 ? info : null;
    const selected = new Map(values.map((v) => [norm(v), v]));
    const big = BIG.has(key);
    let query = '';
    let group = null;
    let word = kw ? kw.value : '';
    let neg = kw ? kw.neg : false;

    const summary = el(big ? 'button' : 'summary', big ? { type: 'button', class: 'casn-check-btn', 'aria-haspopup': 'dialog' } : {});
    const picked = el('span');
    const search = el('input', { type: 'search', id: `casn-search-${i}`, placeholder: big ? 'Ketik untuk mencari…' : 'Cari…', 'aria-label': 'Cari nilai', autocomplete: 'off' });
    const chipBar = el('div', { class: 'casn-chips-bar' });
    const list = el('ul', { class: 'casn-opts' });
    const note = el('p', { class: 'hint casn-opts-note' });
    const sel = el('div', { class: 'casn-picked' });
    const kwBtn = el('button', { type: 'button', class: 'btn-secondary casn-kw', hidden: true });
    const kwHint = el('p', { class: 'hint' }, 'Kata kunci cocok dengan semua yang mengandung kata itu. Bersama pilihan di bawah, keduanya harus cocok.');
    const pop = el('div', { class: 'casn-pop' }, search, ...(kw ? [kwBtn, kwHint] : []), ...(chips ? [chipBar] : []), ...(big ? [sel] : []), list, note);
    const root = big ? el('div', { class: 'casn-check' }, summary, picked) : el('details', { class: 'casn-check' }, summary, picked, pop);

    const sync = () => {
      const names = [...selected.values()];
      const slot = word ? [hidden(`r${kw.slot}_f`, kw.field), hidden(`r${kw.slot}_o`, kw.ops[neg ? 1 : 0]), hidden(`r${kw.slot}_v`, word)] : [];
      picked.replaceChildren(...names.map((v) => hidden(`r${i}_v`, v)), ...slot);
      const shown = word ? [...names, `“${word}”`] : names;
      summary.textContent = !shown.length ? placeholder : shown.slice(0, 2).join(', ') + (shown.length > 2 ? ` +${shown.length - 2}` : '');
      summary.classList.toggle('casn-has', shown.length > 0);
      if (!big) return;
      const chip = (label, drop) => {
        const b = el('button', { type: 'button', class: 'casn-chip', textContent: `${label} ×`, title: 'Hapus' });
        b.addEventListener('click', () => { drop(); sync(); render(); });
        return b;
      };
      sel.replaceChildren(...(shown.length ? [
        el('span', { class: 'casn-picked-label', textContent: `Terpilih (${shown.length})` }),
        ...names.map((v) => chip(v, () => selected.delete(norm(v)))),
        ...(word ? [chip(`Kata kunci: ${word}`, () => { word = ''; })] : []),
        (() => { const c = el('button', { type: 'button', class: 'casn-clear', textContent: 'Hapus semua' }); c.addEventListener('click', () => { selected.clear(); word = ''; sync(); render(); }); return c; })(),
      ] : []));
    };
    const render = () => {
      const q = norm(query);
      const rows = facet.filter(([v, , g]) => (!q || norm(v).includes(q)) && (group === null || String(g) === String(group)));
      rows.sort((x, y) => (selected.has(norm(y[0])) - selected.has(norm(x[0]))) || (y[1] - x[1]));
      list.replaceChildren(...rows.slice(0, MAX).map(([v, n]) => {
        const box = el('input', { type: 'checkbox', checked: selected.has(norm(v)) });
        box.addEventListener('change', () => {
          if (box.checked) selected.set(norm(v), v); else selected.delete(norm(v));
          sync();
          if (big) render();
        });
        return el('li', { class: n ? '' : 'casn-zero' }, el('label', {}, box, el('span', { textContent: v }), el('small', { textContent: n.toLocaleString('id-ID') })));
      }));
      note.textContent = rows.length > MAX ? `Menampilkan ${MAX} dari ${rows.length.toLocaleString('id-ID')}. Ketik untuk mempersempit.`
        : rows.length ? `${rows.length.toLocaleString('id-ID')} pilihan` : 'Tidak ada pilihan yang cocok.';
      if (kw) {
        kwBtn.hidden = !q;
        kwBtn.textContent = `Pakai “${query.trim()}” sebagai kata kunci`;
      }
    };
    const useWord = () => {
      if (!query.trim()) return;
      word = query.trim().replace(/\s+/g, ' ');
      query = search.value = '';
      sync();
      render();
    };

    search.addEventListener('input', () => { query = search.value; render(); });
    if (kw) {
      kwBtn.addEventListener('click', useWord);
      search.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); useWord(); } });
    }
    if (chips) {
      const mk = (label, value) => {
        const b = el('button', { type: 'button', class: 'casn-chip', textContent: label, 'aria-pressed': String(group === value) });
        b.addEventListener('click', () => {
          group = value;
          chipBar.querySelectorAll('.casn-chip').forEach((c) => c.setAttribute('aria-pressed', String(c === b)));
          render();
        });
        return b;
      };
      chipBar.append(mk('Semua', null), ...chips.values.map((g) => mk(chips.label === 'Tingkat' ? `Tingkat ${g}` : g, g)));
      chipBar.firstChild.setAttribute('aria-pressed', 'true');
    }
    if (big) {
      summary.addEventListener('click', () => {
        pickTitle.textContent = (cols[key] || {}).label || placeholder;
        pickBody.replaceChildren(pop);
        opener = summary;
        picker.showModal();
        render();
        search.focus();
      });
      root.setNegated = (v) => { neg = v; sync(); };
    } else {
      root.addEventListener('toggle', () => { if (root.open) { render(); search.focus(); } });
    }
    sync();
    return root;
  }

  // Dropdown kunci menutup bila klik di luar atau tekan Esc.
  document.addEventListener('click', (e) => {
    document.querySelectorAll('.casn-keys .casn-check[open], .casn-profile .casn-check[open]').forEach((d) => { if (!d.contains(e.target)) d.open = false; });
  }, on);
  document.addEventListener('keydown', (e) => {
    const d = e.target.closest('.casn-keys .casn-check[open], .casn-profile .casn-check[open]');
    if (e.key === 'Escape' && d) { d.open = false; d.querySelector('summary').focus(); }
  }, on);

  // ---------------------------------------------------------------- filter kunci
  // Tiap kontrol dipetakan ke satu (kolom, operator). Filter dari URL yang cocok mengisi kontrolnya;
  // sisanya jatuh ke filter lanjutan, jadi URL lama dan filter tersimpan tetap berlaku.
  function buildKeys(filters) {
    const left = filters.slice();
    const take = (field, op) => {
      const n = left.findIndex((f) => f.field === field && f.op === op);
      return n < 0 ? null : left.splice(n, 1)[0];
    };
    S.key_filters.forEach((k, n) => {
      const i = n * 2;
      const labelId = `casn-key-${k.id}`;
      const box = el('div', { class: 'casn-key', role: 'group', 'aria-labelledby': labelId }, el('span', { class: 'casn-key-label', id: labelId, textContent: k.label }));
      if (k.kind === 'pick') {
        const f = take(k.field, k.op) || take(k.field, k.op_not);
        let neg = !!f && f.op === k.op_not;
        // Kata kunci (daftar panjang saja): satu baris "mengandung kata" di slot i+1, dibalik bersama sakelar Kecualikan.
        let kw = null;
        if (BIG.has(k.field)) {
          const ops = cols[k.field].type === 'list' ? ['has_any', 'has_none'] : ['contains', 'not_contains'];
          let w = take(k.field, ops[neg ? 1 : 0]);
          if (!f && !w) { w = take(k.field, ops[1]); neg = !!w; }
          if (w && w.values.length !== 1) { left.push(w); w = null; neg = !!f && f.op === k.op_not; }
          kw = { slot: i + 1, field: k.field, ops, value: w ? w.values[0] : '', neg };
        }
        const op = hidden(`r${i}_o`, neg ? k.op_not : k.op);
        const dropdown = combo(i, k.field, S.facets[k.field], f ? f.values : [], 'Semua', kw);
        dropdown.classList.toggle('casn-neg', neg);
        // Sakelar "Kecualikan": pilihan yang dicentang dibuang dari hasil (operator "bukan"/"tanpa").
        const sw = el('input', { type: 'checkbox', checked: neg });
        sw.addEventListener('change', () => {
          op.value = sw.checked ? k.op_not : k.op;
          dropdown.classList.toggle('casn-neg', sw.checked);
          if (dropdown.setNegated) dropdown.setNegated(sw.checked);
        });
        box.prepend(el('div', { class: 'casn-key-head' }, box.firstChild, el('label', { class: 'casn-neg-sw' }, sw, 'Kecualikan')));
        box.append(hidden(`r${i}_f`, k.field), op, dropdown);
      } else if (k.kind === 'number') {
        const f = take(k.field, k.op);
        box.append(hidden(`r${i}_f`, k.field), hidden(`r${i}_o`, k.op),
          el('input', { type: 'number', min: 0, step: 'any', name: `r${i}_v`, value: f ? f.values[0] : '', placeholder: 'Semua', 'aria-labelledby': labelId }));
      } else { // age: satu isian umur jadi dua filter (usia_min <= umur dan usia_max >= umur)
        let a = take('usia_min', 'lte');
        let b = take('usia_max', 'gte');
        if (!(a && b && a.values[0] === b.values[0])) { if (a) left.push(a); if (b) left.push(b); a = b = null; }
        const lo = hidden(`r${i}_v`, a ? a.values[0] : '');
        const hi = hidden(`r${i + 1}_v`, a ? a.values[0] : '');
        const age = el('input', { type: 'number', min: 0, max: 100, id: 'casn-age', value: a ? a.values[0] : '', placeholder: 'Semua', 'aria-labelledby': labelId });
        age.addEventListener('input', () => { lo.value = hi.value = age.value; });
        box.append(hidden(`r${i}_f`, 'usia_min'), hidden(`r${i}_o`, 'lte'), lo, hidden(`r${i + 1}_f`, 'usia_max'), hidden(`r${i + 1}_o`, 'gte'), hi, age);
      }
      // Usia di paling atas; kontrol sekunder ("more") masuk ke bagian Filter lainnya.
      if (k.kind === 'age') keysEl.prepend(box);
      else (k.more ? moreEl : keysEl).append(box);
    });
    moreBox.open = [...moreEl.querySelectorAll('input[name$="_v"]')].some((i) => i.value.trim());
    return left;
  }

  // ---------------------------------------------------------------- filter lanjutan
  const advBox = document.getElementById('casn-adv');
  const empty = document.getElementById('casn-empty');
  const toggleEmpty = () => { if (empty) empty.hidden = rowsEl.children.length > 0; };

  function addRow(f = {}) {
    const i = seq++;
    const field = el('select', { name: `r${i}_f`, 'aria-label': 'Kolom' },
      ...S.columns.map((c) => option(c.key, c.label, c.key === f.field)));
    const op = el('select', { name: `r${i}_o`, 'aria-label': 'Operator' });
    const val = el('div', { class: 'casn-val' });
    const rm = el('button', { type: 'button', class: 'casn-rm', 'aria-label': 'Hapus filter', textContent: '×' });
    const row = el('div', { class: 'casn-row' }, field, op, val, rm);

    const fillOps = (wanted) => {
      const ops = S.operators[field.value];
      op.replaceChildren(...ops.map(([code, label]) => option(code, label, code === wanted)));
    };
    const fillVal = (values) => {
      const col = cols[field.value];
      const arity = S.operators[col.key].find(([code]) => code === op.value)[2];
      const facet = S.facets[col.key];
      val.replaceChildren();
      if (arity === 0) return;
      const isNumber = col.type === 'number' || op.value.startsWith('count_');
      if (arity === 2) {
        val.append(
          el('input', { type: 'number', step: 'any', name: `r${i}_v`, value: values[0] ?? '', placeholder: 'dari', 'aria-label': 'Nilai awal' }),
          el('input', { type: 'number', step: 'any', name: `r${i}_v`, value: values[1] ?? '', placeholder: 'sampai', 'aria-label': 'Nilai akhir' }),
        );
      } else if (isNumber) {
        val.append(el('input', { type: 'number', step: 'any', name: `r${i}_v`, value: values[0] ?? '', placeholder: 'angka', 'aria-label': 'Nilai' }));
      } else if (facet && PICK_OPS.has(op.value)) {
        val.append(combo(i, col.key, facet, values));
      } else {
        const attrs = { type: 'text', class: 'casn-text', name: `r${i}_v`, value: values.join('; '), placeholder: 'beberapa nilai: pisahkan dengan ;', autocomplete: 'off', 'aria-label': 'Nilai' };
        if (facet) {
          const id = `casn-dl-${i}`;
          attrs.list = id;
          val.append(el('datalist', { id }, ...facet.map(([v]) => el('option', { value: v }))));
        }
        val.append(el('input', attrs));
      }
    };

    fillOps(f.op);
    fillVal(f.values || []);
    field.addEventListener('change', () => { fillOps(); fillVal([]); });
    op.addEventListener('change', () => fillVal([]));
    rm.addEventListener('click', () => { row.remove(); toggleEmpty(); });
    rowsEl.append(row);
    toggleEmpty();
    return row;
  }

  document.getElementById('casn-add').addEventListener('click', () => {
    const row = addRow();
    row.querySelector('select').focus();
  });

  const extra = buildKeys(S.filters);
  extra.forEach(addRow);
  advBox.open = extra.length > 0;
  toggleEmpty();

  // Teks "a; b; c" dikirim sebagai tiga nilai (r0_v berulang), dan kontrol kunci yang kosong tidak
  // ikut mengirim kolom/operatornya (URL tetap pendek). Dipulihkan setelahnya agar tombol Back utuh.
  form.addEventListener('submit', () => {
    const restore = [];
    form.querySelectorAll('.casn-text').forEach((input) => {
      const parts = input.value.split(';').map((s) => s.trim()).filter(Boolean);
      const name = input.name;
      input.removeAttribute('name');
      const extras = parts.map((p) => hidden(name, p));
      form.append(...extras);
      restore.push(() => { input.name = name; extras.forEach((h) => h.remove()); });
    });
    form.querySelectorAll('.casn-keys input[name$="_f"], .casn-keys input[name$="_o"]').forEach((h) => {
      const prefix = h.name.slice(0, h.name.lastIndexOf('_'));
      const filled = [...form.querySelectorAll(`input[name="${prefix}_v"]`)].some((v) => v.value.trim());
      if (!filled) { h.disabled = true; restore.push(() => { h.disabled = false; }); }
    });
    form.querySelectorAll('.casn-keys input[name$="_v"], #casn-x').forEach((x) => {
      if (!x.value.trim()) { x.disabled = true; restore.push(() => { x.disabled = false; }); }
    });
    setTimeout(() => restore.forEach((fn) => fn()), 0);
  });

  // ---------------------------------------------------------------- rel filter
  // Terbuka di layar lebar (pilihan diingat), laci di layar sempit. Tanpa JS rel selalu tampil.
  const root = document.querySelector('.casn');
  const layout = root.querySelector('.casn-layout');
  const railBtn = document.getElementById('casn-rail-toggle');
  const wide = matchMedia('(min-width: 1100px)');
  const RAIL = 'bimbim.casn.rail';
  const setRail = (open, remember) => {
    layout.dataset.rail = open ? 'open' : 'closed';
    railBtn.setAttribute('aria-expanded', String(open));
    if (remember && wide.matches) localStorage.setItem(RAIL, JSON.stringify(open));
  };
  root.classList.add('casn-js');
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(RAIL)); } catch (e) { /* abaikan */ }
  setRail(wide.matches ? saved !== false : false);
  railBtn.addEventListener('click', () => setRail(layout.dataset.rail !== 'open', true));
  document.getElementById('casn-rail-close').addEventListener('click', () => { setRail(false); railBtn.focus(); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !wide.matches && layout.dataset.rail === 'open' && !e.target.closest('.casn-check[open], dialog')) { setRail(false); railBtn.focus(); }
  }, on);

  // Tinggi rel dibatasi sisa layar dari posisinya sekarang, jadi tombol "Terapkan filter" selalu terlihat.
  const rail = document.getElementById('casn-rail');
  let tick = 0;
  const fit = () => { tick = 0; rail.style.setProperty('--rail-top', `${Math.max(68, rail.getBoundingClientRect().top)}px`); };
  const queueFit = () => { if (!tick) tick = requestAnimationFrame(fit); };
  addEventListener('scroll', queueFit, { passive: true, signal: ctl.signal });
  addEventListener('resize', queueFit, on);
  fit();

  // ---------------------------------------------------------------- filter favorit
  // Query string yang sedang diterapkan, disimpan di browser ini saja.
  const STORE = 'bimbim.casn.saved';
  const savedBox = document.getElementById('casn-saved');
  const savedList = document.getElementById('casn-saved-list');
  const nameInput = document.getElementById('casn-save-name');
  const readSaved = () => {
    try { return JSON.parse(localStorage.getItem(STORE)) || []; } catch (e) { return []; }
  };
  const writeSaved = (items) => { localStorage.setItem(STORE, JSON.stringify(items)); renderSaved(); };
  const currentQuery = () => params().toString();
  function renderSaved() {
    const items = readSaved();
    savedList.replaceChildren(...items.map((it, n) => {
      const link = el('a', { href: H.href ? H.href(it.query) : `${location.pathname}?${it.query}`, textContent: it.name });
      const del = el('button', { type: 'button', class: 'casn-chip-x', 'aria-label': `Hapus filter ${it.name}`, textContent: '×' });
      del.addEventListener('click', () => writeSaved(readSaved().filter((_, k) => k !== n)));
      return el('li', {}, link, del);
    }));
    savedBox.hidden = false;
  }
  document.getElementById('casn-save').addEventListener('click', () => {
    const name = nameInput.value.trim();
    const query = currentQuery();
    if (!/_f=|(^|&)(q|x)=/.test(query)) { nameInput.setCustomValidity('Terapkan minimal satu filter dulu.'); nameInput.reportValidity(); return; }
    if (!name) { nameInput.setCustomValidity('Beri nama dulu.'); nameInput.reportValidity(); return; }
    nameInput.setCustomValidity('');
    writeSaved([...readSaved().filter((it) => it.name !== name), { name, query }]);
    nameInput.value = '';
  });
  nameInput.addEventListener('input', () => nameInput.setCustomValidity(''));
  renderSaved();

  // ---------------------------------------------------------------- tabel
  const table = document.getElementById('casn-table');
  const store = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch (e) { return fallback; } };

  // Pilihan di toolbar langsung diterapkan; tanpa JS tombol "Cari" tetap menerapkannya.
  document.querySelectorAll('.casn-toolbar [data-auto]').forEach((sel) => sel.addEventListener('change', () => sel.form.requestSubmit()));
  // Pilihan "(tidak)" pada Kelompokkan tidak perlu muncul di URL.
  document.querySelector('.casn-toolbar').addEventListener('submit', () => {
    const g = document.getElementById('casn-group');
    if (!g.value) { g.disabled = true; setTimeout(() => { g.disabled = false; }, 0); }
  });

  // Menu Kolom dan Ekspor menutup bila klik di luar.
  document.addEventListener('click', (e) => { document.querySelectorAll('.casn-cols[open]').forEach((c) => { if (!c.contains(e.target)) c.open = false; }); }, on);
  document.addEventListener('keydown', (e) => {
    const m = e.key === 'Escape' && document.querySelector('.casn-cols[open]');
    if (m) { m.open = false; m.querySelector('summary').focus(); }
  }, on);

  if (table) {
    // Detail baris dibuka lewat tombol panah terpisah, jadi teks sel bebas diblok dan disalin.
    table.addEventListener('click', (e) => {
      const btn = e.target.closest('.casn-exp');
      if (!btn) return;
      const open = btn.getAttribute('aria-expanded') !== 'true';
      btn.setAttribute('aria-expanded', String(open));
      document.getElementById(btn.getAttribute('aria-controls')).hidden = !open;
    });

    // Kolom yang tampil: disimpan sebagai daftar kunci yang terlihat; kosong = bawaan server.
    const heads = [...table.querySelectorAll('thead th[data-col]')];
    const defaults = heads.filter((h) => !h.hasAttribute('data-default-hidden')).map((h) => h.dataset.col);
    let visible = store('bimbim.casn.cols', null) || defaults;
    const applyCols = () => {
      table.querySelectorAll('[data-col]').forEach((c) => { c.hidden = !visible.includes(c.dataset.col); });
      table.querySelectorAll('.casn-detail-row > td, td.casn-empty').forEach((c) => { c.colSpan = visible.length + 1; });
    };
    const pop = document.getElementById('casn-cols-pop');
    pop.append(...heads.map((h) => {
      const box = el('input', { type: 'checkbox', checked: visible.includes(h.dataset.col) });
      box.addEventListener('change', () => {
        visible = heads.map((x) => x.dataset.col).filter((k) => (k === h.dataset.col ? box.checked : visible.includes(k)));
        localStorage.setItem('bimbim.casn.cols', JSON.stringify(visible));
        applyCols();
      });
      return el('label', {}, box, el('span', { textContent: h.dataset.label }));
    }), el('button', { type: 'button', class: 'btn-secondary', textContent: 'Kembalikan bawaan' }));
    pop.lastChild.addEventListener('click', () => {
      visible = defaults;
      localStorage.removeItem('bimbim.casn.cols');
      pop.querySelectorAll('input').forEach((b, n) => { b.checked = defaults.includes(heads[n].dataset.col); });
      applyCols();
    });
    applyCols();

    // Mode padat.
    const dense = document.getElementById('casn-density');
    const setDense = (on) => { table.classList.toggle('casn-dense', on); dense.setAttribute('aria-pressed', String(on)); };
    setDense(store('bimbim.casn.dense', false));
    dense.addEventListener('click', () => {
      const on = !table.classList.contains('casn-dense');
      setDense(on);
      localStorage.setItem('bimbim.casn.dense', JSON.stringify(on));
    });

    // Bintang, catatan, pilih baris untuk ekspor, dan salin.
    const live = document.getElementById('casn-live');
    const say = (msg) => { live.textContent = msg; };
    const post = (body) => fetch(table.dataset.markUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error('Gagal menyimpan'))));
    const copy = (text, btn, done = 'Tersalin ✓') => navigator.clipboard.writeText(text).then(() => {
      const was = btn.textContent;
      btn.textContent = done;
      setTimeout(() => { btn.textContent = was; }, 1500);
    }, () => say('Browser menolak akses clipboard.'));

    table.addEventListener('click', (e) => {
      const star = e.target.closest('.casn-star');
      const cp = e.target.closest('.casn-copy');
      if (star) {
        post({ id: star.dataset.id, starred: star.getAttribute('aria-pressed') !== 'true' }).then((res) => {
          star.setAttribute('aria-pressed', String(res.mark.starred));
          document.getElementById('casn-star-total').textContent = res.total;
        }, () => say('Gagal menyimpan tanda.'));
      } else if (cp) copy(cp.dataset.text, cp);
    });
    table.addEventListener('change', (e) => {
      const note = e.target.closest('.casn-note-input');
      if (note) {
        post({ id: note.dataset.id, note: note.value }).then((res) => {
          const tag = table.querySelector(`[data-note-for="${note.dataset.id}"]`);
          tag.hidden = !res.mark.note;
          tag.title = res.mark.note;
          say('Catatan tersimpan.');
        }, () => say('Gagal menyimpan catatan.'));
      }
      if (e.target.matches('.casn-pick, #casn-all')) {
        const boxes = [...table.querySelectorAll('.casn-pick')];
        if (e.target.id === 'casn-all') boxes.forEach((b) => { b.checked = e.target.checked; });
        const ids = boxes.filter((b) => b.checked).map((b) => b.value);
        const sel = document.getElementById('casn-sel');
        sel.hidden = !ids.length;
        ['csv', 'xlsx'].forEach((fmt) => {
          const p = params();
          p.set('ids', ids.join(','));
          p.set('format', fmt);
          const a = document.getElementById(`casn-sel-${fmt}`);
          a.href = `${table.dataset.export}?${p}`;
          a.textContent = fmt === 'csv' ? `Ekspor ${ids.length} terpilih CSV` : 'XLSX';
        });
      }
    });
    const link = document.getElementById('casn-copylink');
    if (link) link.addEventListener('click', () => {
      const p = params();
      copy(H.shareUrl ? H.shareUrl(p.toString()) : `${location.origin}${location.pathname}${p.toString() ? `?${p}` : ''}`, link);
    });

  }

  // ---------------------------------------------------------------- profil (opsional)
  // Isian profil hanya diterjemahkan menjadi baris filter lewat URL; yang kosong dilewati.
  const profileGrid = document.getElementById('casn-profile-grid');
  if (profileGrid) {
    const PKEY = 'bimbim.casn.profil';
    const saved = store(PKEY, {});
    const FIELDS = [
      { id: 'prodi', label: 'Program studi', field: 'nama_pendidikan', op: 'is_any', i: 90 },
      { id: 'wilayah', label: 'Wilayah tujuan', field: 'wilayah', op: 'in', i: 91 },
      { id: 'status', label: 'Status formasi (umum, disabilitas, dst.)', field: 'jenis_formasi', op: 'in', i: 92 },
    ];
    const age = el('input', { type: 'number', min: 0, max: 100, id: 'casn-profile-age', value: saved.age ?? '', placeholder: 'Kosongkan bila tidak perlu' });
    profileGrid.append(el('div', { class: 'casn-key' }, el('label', { class: 'casn-key-label', htmlFor: 'casn-profile-age', textContent: 'Umur' }), age));
    FIELDS.forEach((f) => {
      const labelId = `casn-profile-${f.id}`;
      profileGrid.append(el('div', { class: 'casn-key', role: 'group', 'aria-labelledby': labelId },
        el('span', { class: 'casn-key-label', id: labelId, textContent: f.label }), combo(f.i, f.field, S.facets[f.field], saved[f.id] || [], 'Semua')));
    });
    const msg = document.getElementById('casn-profile-msg');
    const picked = (f) => [...profileGrid.querySelectorAll(`input[name="r${f.i}_v"]`)].map((n) => n.value);
    const indexes = (p) => [...new Set([...p.keys()].map((k) => /^r(\d+)_[fov]$/.exec(k)).filter(Boolean).map((m) => +m[1]))];
    const setFilter = (p, field, op, values) => {
      indexes(p).filter((n) => p.get(`r${n}_f`) === field && p.get(`r${n}_o`) === op).forEach((n) => ['f', 'o', 'v'].forEach((s) => p.delete(`r${n}_${s}`)));
      const n = Math.max(39, ...indexes(p)) + 1;
      p.set(`r${n}_f`, field);
      p.set(`r${n}_o`, op);
      values.forEach((v) => p.append(`r${n}_v`, v));
    };

    document.getElementById('casn-profile-apply').addEventListener('click', () => {
      const profile = { age: age.value.trim(), ...Object.fromEntries(FIELDS.map((f) => [f.id, picked(f)])) };
      if (!profile.age && FIELDS.every((f) => !profile[f.id].length)) { msg.textContent = 'Isi minimal satu hal dulu.'; return; }
      localStorage.setItem(PKEY, JSON.stringify(profile));
      const p = params();
      if (profile.age) { setFilter(p, 'usia_min', 'lte', [profile.age]); setFilter(p, 'usia_max', 'gte', [profile.age]); }
      FIELDS.forEach((f) => { if (profile[f.id].length) setFilter(p, f.field, f.op, profile[f.id]); });
      go(p.toString());
    });
    document.getElementById('casn-profile-clear').addEventListener('click', () => {
      localStorage.removeItem(PKEY);
      if (H.reload) H.reload(); else location.reload();
    });
  }
};
if (!(window.casnHooks && window.casnHooks.manual)) window.casnInit();
