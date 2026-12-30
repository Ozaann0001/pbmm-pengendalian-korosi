# Changelog

## Unreleased

- Nama file dokumentasi, heading, dan istilah developer memakai istilah standar, misalnya `ARCHITECTURE.md` dan API key.
- Data coating menolak DFT negatif, angka NaN atau Infinity, dan tanggal di masa depan.
- Alert tidak lagi tercatat atau terkirim ganda saat beberapa proses menghitung ulang bersamaan di PostgreSQL.
- Pekerjaan rutin tetap berjalan setelah satu putaran gagal.
- Versi dependency dikunci di `requirements.lock`.

## 0.1.0, 29 Desember 2026

Versi pertama yang dibuka.

- Foto inspeksi enam zona, corrosion score, dan quality check coating.
- Segmentasi karat dengan DeepLabV3+ dan U-Net, serta alat pembandingnya.
- Perkiraan laju korosi dari pengukuran tebal plat.
- Data dan konfigurasi asli perusahaan dipisah dari repository.
