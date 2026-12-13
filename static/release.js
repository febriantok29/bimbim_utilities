// Build & Deploy page: form + confirmation, staged progress, collapsible log, credentials, folder picker.
(() => {
  const cfg = document.querySelector('#rl').dataset;
  const $ = (s) => document.querySelector(s);
  const MARK = { pending: '○', running: '▶', done: '✓', failed: '✗' };
  const MODE_LABEL = { upload: 'Build + upload ke App Store Connect', prepare: 'Siapkan saja', aab: 'Build App Bundle (.aab)' };
  const CLEAN_LABEL = { auto: 'otomatis', yes: 'selalu clean', no: 'lewati clean' };
  const post = (url, data) => fetch(url, { method: 'POST', body: new URLSearchParams(data) });
  const bump = (v) => { const p = (v || '0.0.0').split('.').map(Number); p[2] = (p[2] || 0) + 1; return p.join('.'); };

  // ---------- folder ----------
  const rootInput = $('#rl-root'), rootMsg = $('#rl-root-msg');
  $('#rl-root-save').onclick = async () => {
    const res = await post(cfg.urlFolder, { path: rootInput.value });
    if (res.ok) return location.reload();
    rootMsg.textContent = (await res.json()).error;
  };
  const bd = $('#rl-browse-dialog'), bPath = $('#rl-browse-path'), bList = $('#rl-browse-list'), bUp = $('#rl-browse-up');
  let bCur = '', bParent = null;
  async function loadDir(path) {
    const data = await (await fetch(cfg.urlBrowse + (path ? '?path=' + encodeURIComponent(path) : ''))).json();
    bCur = data.path; bParent = data.parent;
    bPath.textContent = bCur; bUp.disabled = !bParent;
    bList.replaceChildren(...(data.dirs.length ? data.dirs.map((d) => {
      const li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button'; b.style.margin = '0'; b.textContent = '📁 ' + d.name; b.onclick = () => loadDir(d.path);
      li.append(b); return li;
    }) : [Object.assign(document.createElement('li'), { textContent: '(tidak ada subfolder)' })]));
  }
  $('#rl-browse').onclick = () => { bd.showModal(); loadDir(rootInput.value.trim()); };
  bUp.onclick = () => bParent && loadDir(bParent);
  $('#rl-browse-select').onclick = () => { rootInput.value = bCur; bd.close(); };
  $('#rl-browse-cancel').onclick = () => bd.close();

  // ---------- credentials ----------
  const credForm = $('#rl-cred-form');
  if (credForm) {
    const msg = $('#rl-cred-msg');
    credForm.onsubmit = async (e) => {
      e.preventDefault();
      const res = await post(cfg.urlCredentials, new FormData(credForm));
      const data = await res.json();
      if (!res.ok) { msg.textContent = data.error; return; }
      location.reload(); // the values are never returned; the page only shows the new status
    };
    const clear = $('#rl-cred-clear');
    if (clear) clear.onclick = async () => {
      if (!confirm('Hapus Key ID dan Issuer ID dari Keychain?')) return;
      await post(cfg.urlCredentialsDelete, {});
      location.reload();
    };
  }

  // ---------- run form + confirmation ----------
  const dlg = $('#rl-dialog'), form = $('#rl-form'), err = $('#rl-error');
  let current = null; // the selected project
  let last = null;    // last form input, for "Coba lagi" (retry)
  const val = (name) => (form.elements[name] && form.elements[name].type === 'radio'
    ? (form.querySelector(`[name=${name}]:checked`) || {}).value : (form.elements[name] || {}).value) || '';
  const checked = (name) => !!(form.elements[name] && form.elements[name].checked);

  function syncMode() {
    const upload = val('mode') === 'upload';
    $('#rl-version-wrap').hidden = !(upload || cfg.platform === 'android');
    const plist = $('#rl-plist-wrap');
    if (plist) plist.hidden = !upload;
  }
  form.addEventListener('change', syncMode);
  form.onsubmit = (e) => e.preventDefault();

  function openForm(p, prefill) {
    current = p;
    err.textContent = '';
    $('#rl-step1').hidden = false; $('#rl-step2').hidden = true;
    $('#rl-dtitle').textContent = p.name;
    const lastBuild = parseInt(p.build, 10);
    form.reset();
    $('#rl-version').value = prefill ? prefill.version : (p.floor || p.version) ? bump(p.floor || p.version) : '';
    $('#rl-build').value = prefill ? prefill.build : (Number.isFinite(lastBuild) ? lastBuild + 1 : '');
    $('#rl-version-hint').textContent = cfg.platform === 'ios' && p.floor ? `(harus lebih tinggi dari ${p.floor}; ini saran)` : p.version ? `(sebelumnya ${p.version})` : '';
    $('#rl-build-hint').textContent = p.build ? `(sebelumnya ${p.build}; ini saran)` : '';
    if (prefill) for (const [k, v] of Object.entries(prefill.raw)) {
      const el = form.elements[k];
      if (!el) continue;
      if (el.type === 'checkbox') el.checked = v === '1';
      else if (el.length && el[0] && el[0].type === 'radio') [...el].forEach((r) => { r.checked = r.value === v; });
      else el.value = v;
    }
    syncMode();
    dlg.showModal();
  }
  // Delegated: the project buttons arrive after the page opens (lazy-loaded fragment).
  document.addEventListener('click', (e) => {
    const b = e.target.closest('.rl-run');
    if (b) openForm({ path: b.dataset.path, name: b.dataset.name, version: b.dataset.version, build: b.dataset.build, floor: b.dataset.floor });
  });
  const refresh = $('#rl-refresh');
  if (refresh) refresh.onclick = async () => {
    const box = $('#rl-projects');
    box.setAttribute('aria-busy', 'true');
    refresh.disabled = true;
    try {
      const res = await fetch(`${cfg.urlProjects}${cfg.urlProjects.includes('?') ? '&' : '?'}refresh=1`, { headers: { Accept: 'text/html' } });
      if (!res.ok) throw new Error(res.status);
      box.innerHTML = await res.text();
    } catch {
      box.innerHTML = '<p>Gagal memuat daftar proyek. Coba lagi.</p>';
    } finally {
      box.setAttribute('aria-busy', 'false');
      refresh.disabled = false;
    }
  };
  $('#rl-cancel1').onclick = () => dlg.close();
  $('#rl-back').onclick = () => { $('#rl-step1').hidden = false; $('#rl-step2').hidden = true; };

  function fields() {
    const f = { platform: cfg.platform, path: current.path, mode: val('mode'), clean: val('clean'),
      deep: checked('deep') ? '1' : '', version: val('version').trim(), build: val('build').trim(),
      allow_plist: checked('allow_plist') ? '1' : '' };
    return f;
  }

  $('#rl-next').onclick = () => {
    const f = fields();
    const needsVersion = f.mode === 'upload' || cfg.platform === 'android';
    if (needsVersion && !/^\d+\.\d+\.\d+$/.test(f.version)) { err.textContent = 'Nama versi harus x.y.z (contoh 1.8.2).'; return; }
    if (needsVersion && !/^\d{1,9}$/.test(f.build)) { err.textContent = 'Nomor build harus angka bulat.'; return; }
    err.textContent = '';
    const rows = [['Proyek', current.name], ['Mode', MODE_LABEL[f.mode]], ['flutter clean', CLEAN_LABEL[f.clean] + (f.deep ? ' + pembersihan dalam' : '')]];
    if (needsVersion) rows.push(['Versi baru', `${f.version}+${f.build}`], ['Sebelumnya', current.version ? `${current.version}${current.build ? '+' + current.build : ''}` : 'belum tercatat']);
    $('#rl-summary').replaceChildren(...rows.map(([k, v]) => Object.assign(document.createElement('li'), { textContent: `${k}: ${v}` })));
    $('#rl-warn').textContent = f.mode === 'upload'
      ? 'Ini akan membuat IPA lalu mengunggahnya ke App Store Connect. Nomor build yang sudah terunggah tidak bisa dipakai ulang. Tutup Xcode dulu.'
      : cfg.platform === 'android' ? 'Script ini menjalankan git stash, git pull, lalu git stash pop di proyek sebelum build.'
      : 'Hanya menyiapkan proyek; tidak ada yang diunggah.';
    $('#rl-warn').textContent += ' Mac tidak akan tidur sendiri selama build; menutup layar laptop tetap bisa menidurkannya.';
    $('#rl-go').textContent = f.mode === 'upload' ? 'Build & upload' : 'Mulai';
    $('#rl-step1').hidden = true; $('#rl-step2').hidden = false;
  };

  $('#rl-go').onclick = async () => {
    const f = fields();
    const raw = Object.fromEntries(new FormData(form).entries());
    const res = await post(cfg.urlStart, f);
    if (!res.ok) {
      $('#rl-step1').hidden = false; $('#rl-step2').hidden = true;
      err.textContent = (await res.json()).error;
      return;
    }
    last = { project: current, version: f.version, build: f.build, raw };
    dlg.close();
    startWatching(true);
  };

  // ---------- progress ----------
  const box = $('#rl-box'), log = $('#rl-log'), details = $('#rl-details');
  const STATUS_TITLE = { running: 'Sedang berjalan…', completed: 'Selesai', failed: 'Gagal', cancelled: 'Dibatalkan', stopped: 'Dihentikan otomatis', interrupted: 'Terputus' };
  let timer = null, since = 0, polling = false;
  const fmt = (s) => `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, '0')}d`;

  // The server keeps what the form held (no secrets), so "Coba lagi" works even after a reload or a restart.
  const fromRetry = (r) => ({ project: { path: r.path, name: r.name, version: '', build: '', floor: '' }, version: r.version, build: r.build,
    raw: { mode: r.mode, clean: r.clean, deep: r.deep ? '1' : '', allow_plist: r.allow_plist ? '1' : '' } });

  function show(st) {
    box.hidden = false;
    if (st.meta.retry) last = fromRetry(st.meta.retry);
    $('#rl-title').textContent = `${st.meta.project} · ${st.meta.platform_label}: ${STATUS_TITLE[st.status]}`;
    $('#rl-meta').textContent = `${MODE_LABEL[st.meta.mode] || st.meta.mode}${st.meta.version ? ' · ' + st.meta.version + '+' + st.meta.build : ''}${st.status === 'interrupted' ? '' : ' · ' + fmt(st.elapsed)}`;
    $('#rl-steps').replaceChildren(...st.steps.map((s) => Object.assign(document.createElement('li'), { textContent: `${MARK[s.state]} ${s.title}` })));
    const cause = $('#rl-cause');
    cause.hidden = !st.cause;
    cause.textContent = st.cause;
    $('#rl-stop').hidden = st.finished;
    $('#rl-retry').hidden = !(st.finished && st.status !== 'completed' && last);
    if (st.lines.length) {
      const stick = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
      log.append(st.lines.join('\n') + '\n');
      if (stick) log.scrollTop = log.scrollHeight;
    }
    since = st.next;
    if (st.finished && st.status !== 'completed') details.open = true; // not successful: open the log right away
  }

  async function poll() {
    if (polling) return;
    polling = true;
    try {
      const st = await (await fetch(`${cfg.urlStatus}?since=${since}`)).json();
      if (!st) return;
      show(st);
      if (st.finished) { clearInterval(timer); timer = null; }
    } catch (e) {
      $('#rl-title').textContent = 'Tidak bisa membaca status, mencoba lagi…';
    } finally { polling = false; }
  }
  function startWatching(fresh) {
    if (fresh) { log.textContent = ''; since = 0; details.open = false; }
    if (!timer) timer = setInterval(poll, 1000);
    poll();
  }

  $('#rl-stop').onclick = () => post(cfg.urlCancel, {});
  $('#rl-retry').onclick = () => last && openForm(last.project, last);
  $('#rl-copy').onclick = () => navigator.clipboard.writeText(log.textContent);

  // Page (re)opened: show the running job, or the result of the last one if it ended while this page was closed.
  fetch(cfg.urlStatus).then((r) => r.json()).then((st) => {
    if (!st) return;
    if (!st.finished) startWatching(true);
    else { log.textContent = ''; since = 0; show(st); }
  });
})();
