// Tempel di Console browser saat membuka https://sscasn.bkn.go.id/daftar-formasi/ (tab itu, bukan tab lain).
// Mengambil semua event lalu mengunduh satu file: formasi-bkn.json. Tidak ada yang dikirim ke mana pun.
(async () => {
  const API = 'https://api-rekrutmen.bkn.go.id/portal/api';
  const get = async (path) => {
    const res = await fetch(API + path);
    if (!res.ok) throw new Error(`${path} membalas HTTP ${res.status}`);
    const body = await res.json();
    if (body.error || !Array.isArray(body.data)) throw new Error(`${path}: ${body.message || 'bentuk data tidak dikenal'}`);
    return body.data;
  };
  const rows = [];
  for (const ev of await get('/event')) {
    const part = await get('/spf/' + ev.event_id);
    for (const r of part) rows.push({ ...r, event_id: r.event_id ?? ev.event_id, nama_event: r.nama_event ?? ev.nama_event });
    console.log(`${ev.nama_event}: ${part.length} formasi`);
  }
  const fetched_at = new Date().toISOString();
  const a = Object.assign(document.createElement('a'), {
    href: URL.createObjectURL(new Blob([JSON.stringify({ fetched_at, rows })], { type: 'application/json' })),
    download: 'formasi-bkn.json',
  });
  a.click();
  console.log(`Selesai: ${rows.length} formasi. File formasi-bkn.json ada di folder Downloads.`);
})().catch((e) => console.error('Gagal:', e.message));
