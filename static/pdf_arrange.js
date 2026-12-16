// "Atur Halaman PDF": page tiles live in the browser; the server only renders thumbnails (load) and builds the files (build).
(() => {
  const root = document.getElementById('arrange');
  if (!root) return;
  const $ = (sel) => root.querySelector(sel);
  const grid = $('#arrange-grid'), editor = $('#arrange-editor'), statusEl = $('#arrange-status');
  const addInput = document.getElementById('arrange-add');

  let sources = [];   // {name, b64, thumbs[]}
  let tiles = [];     // {src, page, rot, blank, cut}; cut = a new file starts before this tile
  let original = '[]', history = [], selected = -1, dragFrom = -1;

  const say = (msg, isError) => { statusEl.textContent = msg; statusEl.classList.toggle('is-error', !!isError); };
  const remember = () => history.push(JSON.stringify(tiles));

  async function upload(file) {
    const body = new FormData();
    body.append('file', file);
    const res = await fetch(root.dataset.loadUrl, { method: 'POST', body });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Gagal membuka file.');
    return data;
  }
  const addSource = (data) => sources.push({ name: data.name, b64: data.pdf_b64, thumbs: data.pages.map((p) => p.data_uri) }) - 1;
  const tilesOf = (src) => sources[src].thumbs.map((_, i) => ({ src, page: i + 1, rot: 0, blank: false, cut: false }));
  const insertAt = () => (selected >= 0 ? selected + 1 : tiles.length);

  function move(from, to) {
    if (from === to || from < 0 || to < 0 || to >= tiles.length) return;
    remember();
    tiles.splice(to, 0, tiles.splice(from, 1)[0]);
    selected = to;
    render();
  }

  function act(i, what) {
    const t = tiles[i];
    if (what === 'left') return move(i, i - 1);
    if (what === 'right') return move(i, i + 1);
    remember();
    if (what === 'rotate') t.rot = (t.rot + 90) % 360;
    if (what === 'dup') { tiles.splice(i + 1, 0, { ...t, cut: false }); selected = i + 1; }
    if (what === 'cut') t.cut = !t.cut;
    if (what === 'remove') { tiles.splice(i, 1); selected = -1; }
    render();
  }

  function button(label, title, what, i, disabled) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.title = title;
    b.setAttribute('aria-label', `${title} (halaman ${i + 1})`);
    b.disabled = !!disabled;
    b.addEventListener('click', (e) => { e.stopPropagation(); act(i, what); });
    return b;
  }

  function tileEl(t, i) {
    const el = document.createElement('div');
    el.className = 'page-thumb arrange-tile' + (i === selected ? ' is-selected' : '');
    el.draggable = true;
    el.addEventListener('click', () => { selected = selected === i ? -1 : i; render(); });
    el.addEventListener('dragstart', (e) => { dragFrom = i; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(i)); el.classList.add('dragging'); });
    el.addEventListener('dragend', () => { dragFrom = -1; el.classList.remove('dragging'); grid.querySelectorAll('.drop-target').forEach((x) => x.classList.remove('drop-target')); });
    el.addEventListener('dragover', (e) => { if (dragFrom < 0) return; e.preventDefault(); el.classList.add('drop-target'); });
    el.addEventListener('dragleave', () => el.classList.remove('drop-target'));
    el.addEventListener('drop', (e) => { if (dragFrom < 0) return; e.preventDefault(); move(dragFrom, i); });

    if (t.cut && i > 0) {
      const mark = document.createElement('span');
      mark.className = 'cut-mark';
      mark.textContent = '✂ file baru';
      el.append(mark);
    }
    if (t.blank) {
      const blank = document.createElement('div');
      blank.className = 'blank-page';
      blank.textContent = 'Kosong';
      el.append(blank);
    } else {
      const img = document.createElement('img');
      img.src = sources[t.src].thumbs[t.page - 1];
      img.alt = `Halaman ${t.page}`;
      img.style.transform = `rotate(${t.rot}deg)`;
      el.append(img);
    }
    const label = document.createElement('span');
    label.textContent = t.blank ? `${i + 1} · kosong` : `${i + 1}${sources.length > 1 ? ` · f${t.src + 1}` : ''}`;
    const actions = document.createElement('div');
    actions.className = 'tile-actions';
    actions.append(
      button('←', 'Geser ke kiri', 'left', i, i === 0),
      button('→', 'Geser ke kanan', 'right', i, i === tiles.length - 1),
      button('↻', 'Putar 90°', 'rotate', i, t.blank),
      button('⧉', 'Gandakan', 'dup', i),
      button('✂', 'Pecah jadi file baru sebelum halaman ini', 'cut', i, i === 0),
      button('✕', 'Hapus', 'remove', i),
    );
    el.append(label, actions);
    return el;
  }

  function render() {
    grid.replaceChildren(...tiles.map(tileEl));
    const files = 1 + tiles.filter((t, i) => i > 0 && t.cut).length;
    $('#arrange-count').textContent = `${tiles.length} halaman → ${files} file`;
    $('#arrange-undo').disabled = history.length === 0;
    $('#arrange-build').disabled = tiles.length === 0;
  }

  $('#arrange-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    say('Membuka file…');
    $('#arrange-result').replaceChildren();
    try {
      const data = await upload(file);  // replace the state only after the upload, so a doubled change event cannot add the source twice
      sources = [];
      selected = -1;
      history = [];
      tiles = tilesOf(addSource(data));
      original = JSON.stringify(tiles);
      editor.hidden = false;
      say(`${file.name}: ${tiles.length} halaman.`);
      render();
    } catch (err) {
      editor.hidden = true;
      say(err.message, true);
    }
  });

  $('#arrange-undo').addEventListener('click', () => { if (history.length) { tiles = JSON.parse(history.pop()); selected = -1; render(); } });
  $('#arrange-reset').addEventListener('click', () => { remember(); tiles = JSON.parse(original); selected = -1; render(); });
  $('#arrange-blank').addEventListener('click', () => { remember(); const at = insertAt(); tiles.splice(at, 0, { blank: true, rot: 0, cut: false }); selected = at; render(); });
  $('#arrange-add-btn').addEventListener('click', () => addInput.click());
  addInput.addEventListener('change', async () => {
    const file = addInput.files[0];
    addInput.value = '';
    if (!file) return;
    say('Menambah file…');
    try {
      const fresh = tilesOf(addSource(await upload(file)));
      remember();
      const at = insertAt();
      tiles.splice(at, 0, ...fresh);
      selected = at;
      say(`${file.name}: ${fresh.length} halaman ditambahkan.`);
      render();
    } catch (err) {
      say(err.message, true);
    }
  });

  // Empty = no limit; otherwise whole KB, at least 10 (the server enforces the same).
  function maxKb() {
    const raw = parseFloat($('#arrange-max').value);
    if (!$('#arrange-max').value.trim()) return null;
    const kb = Math.round(raw * ($('#arrange-unit').value === 'MB' ? 1024 : 1));
    if (!(kb >= 10)) throw new Error('Ukuran maksimal minimal 10 KB.');
    return kb;
  }

  $('#arrange-build').addEventListener('click', async () => {
    const result = $('#arrange-result');
    say('Menyusun PDF…');
    try {
      const limit = maxKb();
      const res = await fetch(root.dataset.buildUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sources: sources.map((s) => s.b64),
          layout: tiles.map((t) => (t.blank ? { blank: true } : { src: t.src, page: t.page, rot: t.rot })),
          cuts: tiles.flatMap((t, i) => (i > 0 && t.cut ? [i] : [])),
          name: sources[0].name,
          filename: $('#arrange-name').value,
          max_kb: limit,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Gagal menyusun PDF.');
      showResult(result, data);
      say(data.warnings && data.warnings.length ? 'Selesai, tapi ada file yang belum sekecil batas.' : 'Selesai.');
    } catch (err) {
      say(err.message, true);
    }
  });

  function showResult(box, data) {
    const wrap = document.createElement('div');
    wrap.className = 'result';
    const title = document.createElement('h2');
    title.textContent = `Hasil (${data.files.length} file)`;
    const list = document.createElement('ul');
    list.className = 'file-list';
    for (const f of data.files) {
      const li = document.createElement('li');
      const row = document.createElement('div');
      row.className = 'file-list-row';
      const name = document.createElement('span');
      name.textContent = f.name;
      const size = document.createElement('span');
      size.className = 'file-meta';
      size.textContent = f.size;
      const link = document.createElement('a');
      link.className = 'btn-download';
      link.href = f.data_uri;
      link.download = f.name;
      link.textContent = 'Download';
      row.append(name, size, link);
      li.append(row);
      list.append(li);
    }
    wrap.append(title);
    for (const w of data.warnings || []) {
      const note = document.createElement('p');
      note.className = 'hint is-error';
      note.textContent = w;
      wrap.append(note);
    }
    wrap.append(list);
    if (data.zip) {
      const actions = document.createElement('div');
      actions.className = 'result-actions';
      const zip = document.createElement('a');
      zip.className = 'btn-download';
      zip.href = data.zip.data_uri;
      zip.download = data.zip.name;
      zip.textContent = 'Download semua (.zip)';
      actions.append(zip);
      wrap.append(actions);
    }
    box.replaceChildren(wrap);
    wrap.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
})();
