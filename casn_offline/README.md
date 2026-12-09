# Filter Formasi CASN, satu file HTML

Hasilnya satu file, `formasi-casn.html` (di folder ini): data, CSS, dan JS tertanam di dalamnya. Cukup klik dua kali, jalan offline di Mac, Windows, dan HP, tanpa instalasi.

    .venv/bin/python casn_offline/build.py --untuk "nama"

Hasil build disimpan di `casn_offline/dibagikan/<nama>/formasi-casn.html` (folder ini tidak masuk git). `--untuk` wajib dan hanya menentukan nama folder; untuk dirimu sendiri pakai `--untuk "saya"`.

Isi folder: `build.py` (pembuatnya), `src/` (kode sumber; tidak perlu dibuka).

## Memperbarui data
BKN memblokir akses program (`403 bot access not allowed`), jadi tidak ada sinkron otomatis. Data diambil lewat browser sendiri:

- **Dari file HTML**: tombol **Perbarui data** di bagian atas membuka panduan langkah demi langkah (Windows dan Mac): buka sscasn.bkn.go.id, tempel skrip di Console, lalu pilih file `formasi-bkn.json` yang terunduh. Data baru langsung dipakai dan tersimpan di browser itu (IndexedDB). "Pakai data bawaan file" mengembalikannya. Berlaku untuk penerima file juga, tanpa Python.
- **Dari bimbim utils**: tombol **Perbarui data** di halaman Filter Formasi CASN membuka panduan yang sama, dengan formulir unggah.
- **Dari terminal**: `.venv/bin/python casn_offline/build.py --dari ~/Downloads/formasi-bkn.json` memasukkan file ke cache; lalu bangun lagi dengan `--untuk` supaya data baru ikut tertanam di salinan yang akan dikirim.

File yang rusak atau jauh lebih kecil dari data sekarang ditolak tanpa mengubah apa pun. Cache lama dicadangkan ke `backup/`.

Panduan dan skrip Console ada di `static/casn_update_guide.html` dan `static/casn_ambil_data_bkn.js` (dipakai bersama oleh bimbim utils dan file HTML ini).

## Catatan
- `build.py --fresh` masih ada tapi tidak bisa jalan selama BKN memblokir program.
- Bintang, catatan, filter tersimpan, dan profil disimpan di browser pemakai (`localStorage`), bukan di file.
- Butuh browser yang punya `DecompressionStream`: Chrome/Edge 80+, Safari 16.4+, Firefox 113+. Memperbarui data dari file HTML butuh komputer (langkah di Console tidak ada di HP).
- `engine.js` adalah terjemahan `tools/casn_formasi.py`, `render.js` terjemahan `templates/casn_formasi.html`; ubah keduanya bersamaan.
