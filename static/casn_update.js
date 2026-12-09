// Panduan "Perbarui data" CASN (dipakai halaman Flask dan file HTML offline): pilihan Windows/Mac dan tombol salin skrip.
(() => {
  const mac = /Mac|iPhone|iPad/i.test((navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '');
  document.querySelectorAll('.casn-guide').forEach((root) => {
    const set = (os) => {
      root.dataset.os = os;
      root.querySelectorAll('.casn-os button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.os === os)));
    };
    set(mac ? 'mac' : 'win');
    root.querySelectorAll('.casn-os button').forEach((b) => b.addEventListener('click', () => set(b.dataset.os)));
    const btn = root.querySelector('[data-casn-copy]'), box = root.querySelector('[data-casn-script]');
    btn.addEventListener('click', async () => {
      const label = btn.textContent;
      try { await navigator.clipboard.writeText(box.value); btn.textContent = 'Tersalin ✓'; }
      catch {
        box.closest('details').open = true; box.focus(); box.select(); // cadangan: pengguna menyalin sendiri
        btn.textContent = document.execCommand('copy') ? 'Tersalin ✓' : 'Tekan Ctrl/⌘ + C';
      }
      setTimeout(() => { btn.textContent = label; }, 2500);
    });
  });
})();
