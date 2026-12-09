/* Render halaman Filter Formasi CASN jadi HTML di browser: padanan templates/casn_formasi.html.
 * Markup (kelas, id, atribut data-*) sengaja sama persis supaya static/style.css dan static/casn_filter.js
 * bekerja tanpa diubah. Ubah template Jinja => ubah di sini juga (utang: dua salinan markup).
 * ctx dibangun standalone.js dengan bentuk yang sama dengan konteks route Flask. */
(function (root) {
  'use strict';

  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  // Untuk tampilan: semua di-escape, hanya <b> dan </b> yang dipulihkan jadi huruf tebal.
  const rich = (s) => esc(s).replace(/&lt;(\/?)b&gt;/gi, '<$1b>');
  const numId = (n) => (typeof n === 'number' ? String(Math.trunc(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '.') : '–');
  const last = (s) => String(s || '').split(' | ').pop();
  const SEP = '<span class="casn-sep">·</span>';

  function status(c) {
    const d = c.data, diff = d.diff && !d.diff.first
      ? `; sinkron terakhir: +${numId(d.diff.added)} baru, −${numId(d.diff.removed)} hilang, ${numId(d.diff.changed)} berubah` : '';
    const tip = `Formasi CPNS/PPPK dari portal SSCASN (BKN), potret data tanggal ${c.fetched}${diff}. File ini bekerja tanpa internet. Untuk data terbaru, pakai tombol “Perbarui data”.`;
    return `<div class="casn-status"><div class="casn-status-text" title="${esc(tip)}"><strong>${numId(d.count)}</strong> formasi ${SEP} data per ${esc(c.fetched)} (${esc(c.age)})</div><button type="button" class="casn-sync btn-secondary" data-casn-open-update>Perbarui data</button></div>`;
  }

  function rail(c) {
    const hid = (n, v) => `<input type="hidden" name="${n}" value="${esc(v)}">`;
    return `<aside class="casn-rail" id="casn-rail" aria-label="Filter">
    <div class="casn-rail-head">
      <h2>Filter</h2>
      ${c.chips.length ? `<span class="casn-count">${c.chips.length} aktif</span><a class="casn-reset" href="?">Reset</a>` : ''}
      <button type="button" class="casn-rail-x" id="casn-rail-close" aria-label="Sembunyikan filter" title="Sembunyikan filter">«</button>
    </div>
    <div class="casn-rail-scroll">
      <form id="casn-form" method="get" action="" data-loading-text="Memfilter…">
        <div id="casn-keys" class="casn-keys"></div>
        <details class="casn-more" id="casn-more">
          <summary>Filter lainnya <span class="hint">wilayah, unit kerja, kuota</span></summary>
          <div id="casn-more-keys" class="casn-keys"></div>
        </details>
        <div class="casn-key casn-key-x">
          <label class="casn-key-label" for="casn-x">Kecualikan kata</label>
          <input type="text" id="casn-x" name="x" value="${esc(c.x)}" placeholder="mis. guru, wali asuh" autocomplete="off" maxlength="100">
          <span class="hint">dicocokkan ke jabatan, instansi, lokasi</span>
        </div>
        <details class="casn-adv" id="casn-adv">
          <summary>Filter lanjutan <span class="hint">gaji, disabilitas, persyaratan</span></summary>
          <div id="casn-rows" class="casn-rows"></div>
          <p id="casn-empty" class="hint" hidden>Belum ada filter lanjutan.</p>
          <button type="button" id="casn-add" class="btn-secondary">+ Tambah filter lanjutan</button>
        </details>
        ${c.sort ? hid('sort', c.sort) + hid('dir', c.desc ? 'desc' : 'asc') : ''}
        ${c.group ? hid('group', c.group) + hid('gsort', c.gsort) + hid('gdir', c.gdesc ? 'desc' : 'asc') : ''}
        ${c.q ? hid('q', c.q) : ''}
        ${c.starred ? hid('starred', '1') : ''}
        ${c.per !== 50 ? hid('per', c.per) : ''}
      </form>
      <details class="casn-profile" id="casn-profile">
        <summary>Profil saya <span class="hint">opsional, tersimpan di browser ini</span></summary>
        <div class="casn-profile-grid" id="casn-profile-grid"></div>
        <div class="casn-profile-actions">
          <button type="button" id="casn-profile-apply">Pakai profil</button>
          <button type="button" id="casn-profile-clear" class="btn-secondary">Hapus profil</button>
          <span class="hint" id="casn-profile-msg" role="status"></span>
        </div>
      </details>
      <details class="casn-saved" id="casn-saved" hidden>
        <summary>Filter tersimpan</summary>
        <ul id="casn-saved-list" class="casn-chips"></ul>
        <span class="casn-save-new">
          <input type="text" id="casn-save-name" placeholder="Nama untuk filter saat ini" aria-label="Nama filter" maxlength="60" autocomplete="off">
          <button type="button" id="casn-save" class="btn-secondary">Simpan</button>
        </span>
      </details>
    </div>
    <div class="casn-rail-foot"><button type="submit" form="casn-form">Terapkan filter</button></div>
  </aside>`;
  }

  function toolbar(c) {
    const cur = c.sort ? `${c.sort}:${c.desc ? 'desc' : 'asc'}` : '';
    const sortKnown = c.sorts.some(([v]) => v === cur);
    return `<form class="casn-toolbar" method="get" action="">
    ${c.toolbarArgs.map(([k, v]) => `<input type="hidden" name="${esc(k)}" value="${esc(v)}">`).join('')}
    <div class="casn-searchrow">
      <div class="casn-search">
        <label for="casn-q" class="sr-only">Cari cepat</label>
        <svg class="casn-search-ico" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input type="search" id="casn-q" name="q" value="${esc(c.q)}" placeholder="Cari jabatan, instansi, lokasi, prodi. Awali -kata untuk membuang" autocomplete="off">
      </div>
      <button type="submit" class="sr-only">Cari</button>
      <button type="button" class="btn-secondary" id="casn-rail-toggle" aria-controls="casn-rail" aria-expanded="true">Filter${c.chips.length ? ` (${c.chips.length})` : ''}</button>
    </div>
    <div class="casn-viewrow">
      <p class="casn-summary" role="status">
        <strong>${numId(c.summary.count)}</strong> formasi cocok
        ${SEP} kuota <strong>${numId(c.summary.quota)}</strong>
      </p>
      ${c.group ? '' : `<label class="casn-pillsel" for="casn-order"><span>Urutkan</span>
        <select id="casn-order" name="order" data-auto>
          <option value="-"${!c.order && !cur ? ' selected' : ''}>Bawaan</option>
          ${cur && !sortKnown ? `<option value="" selected>Kolom ${esc(c.sort)}</option>` : ''}
          ${c.sorts.map(([v, l]) => `<option value="${v}"${c.order === v || (!c.order && cur === v) ? ' selected' : ''}>${l}</option>`).join('')}
        </select>
      </label>`}
      <label class="casn-star-only" title="Tampilkan hanya formasi yang ditandai"><input type="checkbox" name="starred" value="1" data-auto${c.starred ? ' checked' : ''}><span>★ <span class="sr-only">Tertandai saja</span><span id="casn-star-total">${c.starTotal}</span></span></label>
      <details class="casn-menu casn-cols" id="casn-view">
        <summary>Tampilan</summary>
        <div class="casn-cols-pop casn-menu-pop casn-view-pop">
          <div class="casn-field"><label for="casn-group">Kelompokkan</label>
            <select id="casn-group" name="group" data-auto>
              <option value="">(tidak)</option>
              ${c.groupOptions.map(([k, l]) => `<option value="${k}"${k === c.group ? ' selected' : ''}>${l}</option>`).join('')}
            </select>
          </div>
          <div class="casn-field"><label for="casn-per">Per halaman</label>
            <select id="casn-per" name="per" data-auto>
              ${c.pageSizes.map((n) => `<option value="${n}"${n === c.per ? ' selected' : ''}>${n}</option>`).join('')}
            </select>
          </div>
          ${c.group ? '' : `<div class="casn-field"><span class="casn-field-label">Kepadatan</span><button type="button" class="btn-secondary" id="casn-density" aria-pressed="false">Rapat</button></div>
          <p class="casn-menu-title">Kolom</p>
          <div id="casn-cols-pop" class="casn-cols-list"></div>`}
        </div>
      </details>
    </div>
  </form>`;
  }

  function chips(c) {
    if (!c.chips.length) return '';
    return `<ul class="casn-active" aria-label="Filter aktif">
    ${c.chips.map((x) => `<li${x.neg ? ' class="casn-neg-chip"' : ''}><span>${esc(x.text)}</span><a href="${esc(x.url)}" aria-label="Hapus filter ${esc(x.text)}">✕</a></li>`).join('')}
    <li><a class="casn-clear" href="?">Hapus semua</a></li>
  </ul>`;
  }

  function pager(c) {
    if (c.pages <= 1) return '';
    const { page, pages } = c;
    const a = (p, label, title, rel) => `<a href="?${esc(c.qs({ page: p }))}"${rel ? ` rel="${rel}"` : ''} aria-label="${title}" title="${label}">`;
    const back = page > 1 ? `${a(1, 'Pertama', 'Halaman pertama')}«</a>${a(page - 1, 'Sebelumnya', 'Halaman sebelumnya', 'prev')}‹</a>` : '<span aria-hidden="true">«</span><span aria-hidden="true">‹</span>';
    const fwd = page < pages ? `${a(page + 1, 'Berikutnya', 'Halaman berikutnya', 'next')}›</a>${a(pages, 'Terakhir', 'Halaman terakhir')}»</a>` : '<span aria-hidden="true">›</span><span aria-hidden="true">»</span>';
    return `<form class="casn-pager" method="get" action="" aria-label="Pindah halaman">
    ${c.pageArgs.map(([k, v]) => `<input type="hidden" name="${esc(k)}" value="${esc(v)}">`).join('')}
    <span class="casn-pager-count">${c.unit} ${numId((page - 1) * c.pageSize + 1)}–${numId(Math.min(page * c.pageSize, c.totalItems))}</span>
    <span class="casn-pager-nav">
      ${back}
      <label class="casn-goto">Halaman <input type="number" name="page" min="1" max="${pages}" value="${page}" inputmode="numeric" autocomplete="off"> dari ${numId(pages)}</label>
      <button type="submit" class="sr-only">Pergi</button>
      ${fwd}
    </span>
  </form>`;
  }

  function groups(c) {
    const sortLinks = [['quota', 'Kuota'], ['count', 'Jumlah formasi'], ['label', 'Nama']].map(([key, label]) => {
      const dir = c.gsort === key && c.gdesc ? 'asc' : (key === 'label' && c.gsort !== 'label' ? 'asc' : 'desc');
      return `<a href="?${esc(c.qs({ gsort: key, gdir: dir, page: null }))}"${c.gsort === key ? ' aria-current="true"' : ''}>${label}${c.gsort === key ? ' ' + (c.gdesc ? '▼' : '▲') : ''}</a>`;
    }).join('\n    ');
    const items = c.groups.map((g) => `<li class="casn-group">
      <details>
        <summary>
          <span class="casn-g-label">${esc(g.label)}</span>
          <span class="casn-g-num">${numId(g.count)} formasi</span>
          <span class="casn-g-num">kuota ${numId(g.quota)}</span>
          <span class="casn-bar" style="--w: ${Math.round((g.quota * 100 / c.maxQuota) * 10) / 10}%" aria-hidden="true"></span>
        </summary>
        <div class="casn-g-body">
          <table class="casn-table">
            <thead><tr><th scope="col">Jabatan</th><th scope="col">Instansi</th><th scope="col">Lokasi</th><th scope="col">Kuota</th></tr></thead>
            <tbody>
              ${g.sample.map((r) => `<tr><td>${esc(r.nama_jabatan)}</td><td>${esc(r.instansi)}</td><td>${esc(last(r.lokasi_formasi))}</td><td class="casn-num">${numId(r.jumlah)}</td></tr>`).join('')}
            </tbody>
          </table>
          <p class="casn-g-more">
            ${g.count > g.sample.length ? `Menampilkan ${g.sample.length} dengan kuota terbesar. ` : ''}
            <a href="${esc(c.drill(g.label))}">Lihat semua ${numId(g.count)} formasi →</a>
          </p>
        </div>
      </details>
    </li>`).join('') || '<li class="casn-empty">Tidak ada formasi yang cocok dengan filter ini.</li>';
    return `<p class="hint casn-group-note">
    <strong>${numId(c.totalItems)}</strong> kelompok per <strong>${esc(c.groupLabel)}</strong>.
    ${c.groupMulti ? 'Satu formasi bisa masuk lebih dari satu kelompok, jadi jumlah antar kelompok bisa melebihi total.' : ''}
  </p>
  <div class="casn-group-sort" role="group" aria-label="Urutkan kelompok">
    Urutkan:
    ${sortLinks}
  </div>
  <ol class="casn-groups">${items}</ol>`;
  }

  // key, label, kunci urut atau '', tampil bawaan
  const HEADS = [['instansi', 'Instansi', 'instansi', true], ['jabatan', 'Jabatan', 'nama_jabatan', true], ['jenis', 'Jenis', 'jenis_pengadaan', true],
    ['pendidikan', 'Pendidikan', 'group_pendidikan', true], ['prodi', 'Program studi', '', false], ['lokasi', 'Lokasi', 'lokasi_formasi', true],
    ['kuota', 'Kuota', 'jumlah', true], ['usia', 'Usia', 'usia_max', true], ['gaji', 'Gaji', 'penghasilan_max', true],
    ['event', 'Event', 'nama_event', false]];

  function tableRow(r, c) {
    const pr = r.nama_pendidikan ? r.nama_pendidikan.split(' | ') : [];
    const mk = c.marks[String(r.id)] || {};
    const loc = last(r.lokasi_formasi);
    const id = esc(r.id), jab = esc(r.nama_jabatan);
    const prodi = pr.slice(0, 3).join('; ') || '–';
    return `<tr>
          <td class="casn-td-ctl">
            <button type="button" class="casn-star" data-id="${id}" aria-pressed="${mk.starred ? 'true' : 'false'}" aria-label="Tandai ${jab}">★</button>
            <button type="button" class="casn-exp" aria-expanded="false" aria-controls="casn-d${id}" aria-label="Detail ${jab}">▸</button>
          </td>
          <td data-col="instansi">${esc(r.instansi)}</td>
          <td data-col="jabatan" class="casn-jab">${jab}<span class="casn-hasnote" data-note-for="${id}" title="${esc(mk.note)}"${mk.note ? '' : ' hidden'}> ✎</span></td>
          <td data-col="jenis">${esc(r.jenis_pengadaan)}<span class="casn-sub">${esc(r.jenis_formasi)}</span></td>
          <td data-col="pendidikan">${esc(r.group_pendidikan || '–')}</td>
          <td data-col="prodi" hidden>${esc(prodi)}${pr.length > 3 ? `<span class="casn-sub">+${pr.length - 3} lainnya, lihat detail</span>` : ''}</td>
          <td data-col="lokasi" class="casn-loc">${esc(loc)}</td>
          <td data-col="kuota" class="casn-num">${numId(r.jumlah)}</td>
          <td data-col="usia" class="casn-num">${esc(r.usia_min)}–${esc(r.usia_max)}</td>
          <td data-col="gaji" class="casn-num">${r.penghasilan_min !== null && r.penghasilan_min !== undefined ? `${numId(r.penghasilan_min)}<span class="casn-sub">s/d ${numId(r.penghasilan_max)}</span>` : '–'}</td>
          <td data-col="event" hidden>${esc(r.nama_event)}</td>
        </tr>
        <tr class="casn-detail-row" id="casn-d${id}" hidden>
          <td colspan="11">
            <div class="casn-detail-body">
              <div class="casn-note">
                <label for="casn-n${id}">Catatan saya</label>
                <textarea id="casn-n${id}" class="casn-note-input" data-id="${id}" rows="2" maxlength="500" placeholder="mis. tanya HRD soal batas usia">${esc(mk.note)}</textarea>
                <button type="button" class="btn-secondary casn-copy" data-text="${esc(`${r.nama_jabatan} | ${r.instansi} | ${loc} | kuota ${r.jumlah} | usia ${r.usia_min}-${r.usia_max}`)}">Salin ringkasan</button>
              </div>
              <p class="casn-meta">${esc(r.nama_event)} · <span class="mono">${esc(r.jabatan_kode)}</span></p>
              ${r.jobdesc ? `<h4>Uraian tugas</h4><p class="casn-pre">${esc(r.jobdesc)}</p>` : ''}
              ${pr.length ? `<h4>Program studi (${pr.length})</h4><p class="casn-scroll">${esc(pr.join('; '))}</p>` : ''}
              <h4>Lokasi / unit kerja</h4>
              <ul class="casn-path">${String(r.lokasi_formasi || '').split(' | ').map((p) => `<li>${esc(p)}</li>`).join('')}</ul>
              <h4>Persyaratan dokumen (${(r.persyaratan || []).length})</h4>
              <ol class="casn-reqs">
                ${(r.persyaratan || []).map((p) => `<li>${rich(p.nama)}${p.mandatory === 1 || p.mandatory === '1' ? '' : ' <em>(opsional)</em>'}</li>`).join('') || '<li>–</li>'}
              </ol>
            </div>
          </td>
        </tr>`;
  }

  function table(c) {
    const th = HEADS.map(([key, label, skey, shown]) => {
      const active = skey && c.sort === skey;
      const href = `?${esc(c.qs({ sort: skey, dir: active && !c.desc ? 'desc' : 'asc', order: null, page: null }))}`;
      const arrow = active ? (c.desc ? '▼' : '▲') : '⇅';
      return `<th scope="col" data-col="${key}" data-label="${label}"${shown ? '' : ' data-default-hidden hidden'}${active ? ` aria-sort="${c.desc ? 'descending' : 'ascending'}"` : ''}>
            ${skey ? `<a class="casn-sort" href="${href}">${label}<span aria-hidden="true" class="casn-arrow">${arrow}</span></a>` : label}
          </th>`;
    }).join('');
    return `<div class="table-scroll casn-table-wrap">
    <table class="casn-table" id="casn-table" data-mark-url="/casn-formasi/mark">
      <thead>
        <tr>
          <th scope="col" class="casn-th-ctl"></th>
          ${th}
        </tr>
      </thead>
      <tbody>
        ${c.rows.map((r) => tableRow(r, c)).join('') || '<tr><td colspan="11" class="casn-empty">Tidak ada formasi yang cocok dengan filter ini.</td></tr>'}
      </tbody>
    </table>
  </div>`;
  }

  // Isi <div class="casn">…</div> untuk satu konteks tampilan.
  function page(c) {
    const schema = JSON.stringify(c.schema).replace(/</g, '\\u003c');
    return `${status(c)}
  <div class="casn-layout">
  ${rail(c)}
  <div class="casn-main">
  ${toolbar(c)}
  <p id="casn-live" class="hint" role="status"></p>
  ${chips(c)}
  <script id="casn-schema" type="application/json">${schema}</script>
  ${pager(c)}
  ${c.group ? groups(c) : table(c)}
  ${pager(c)}
  </div>
  </div>`;
  }

  const api = { page, esc, numId };
  root.CasnRender = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
