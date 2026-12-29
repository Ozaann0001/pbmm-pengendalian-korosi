# Architecture

```
Foto 6 zona ─> quality check foto ─> model segmentasi ─> score usulan ─> Foreman ─> score akhir
                                                                                        │
Data coating (salt, DFT, suhu) ─> quality check coating ─────────> database ─> alert ─> dashboard
```

Prinsip yang perlu dijaga saat kode dikembangkan:

1. MO tetap dibuat dan ditutup di SAP. Aplikasi ini memberi usulan repainting.
2. Angka dan alert dihitung dengan rumus. Model hanya mengusulkan score atau menandai gambar.
3. Data yang tidak wajar dikembalikan ke pengisi, tidak diperbaiki diam-diam.
4. Semua batas ada di `configs/*.yaml`, tidak ditulis di kode.
5. Nilai yang belum ada ditampilkan kosong, tidak ditebak.

## Project structure

| File | Tugas |
|---|---|
| `core/db.py` | Koneksi database, tabel unit dan alert |
| `corrosion/tables.py` | Tabel korosi |
| `corrosion/routes.py` | API korosi |
| `corrosion/commands.py` | Perintah `pbmm` tambahan |
| `core/alerts.py` | Buat, selesaikan, dan kirim alert. Alert yang sama tidak dibuat dua kali |
| `core/runner.py` | Jalankan semua aturan |
| `corrosion/photo_qc.py` | Tolak foto buram, gelap, terlalu terang, atau terlalu kecil |
| `corrosion/segment.py` | Inference model segmentasi ONNX |
| `corrosion/score.py` | Usulan score 0 sampai 4, quality check coating, uji kesepakatan |
| `corrosion/dataset.py`, `train.py` | Siapkan data, lalu latih DeepLabV3+ atau U-Net |
| `corrosion/unet.py` | U-Net dengan encoder ResNet |
| `corrosion/compare.py` | Pilih model dari hasil uji pada foto yang sama |
| `corrosion/rate_model.py` | Perkiraan tebal plat dan laju korosi (physics-informed) |
| `core/units.py` | Format kode unit dan import daftar unit |
| `core/modules.py` | Temukan modul yang terpasang |
| `api/app.py` | API bersama |
| `api/static/` | Dashboard khusus sistem ini, lihat [USER_INTERFACE.md](USER_INTERFACE.md) |

## User roles

| Role | Akses utama |
|---|---|
| mekanik | Kirim foto inspeksi, isi tebal plat |
| foreman | Verifikasi score, isi tebal plat dan quality check coating |
| planner | Isi quality check coating, hitung ulang alert |
| spv | Lihat semua dashboard |
| sistem | Kirim data otomatis dari integrasi |
| admin | Semua |

Dokumentasi API otomatis tersedia di `/docs` kalau aplikasi dijalankan dengan `PBMM_DEV=1`. Di server halaman itu ditutup.

API key cukup untuk pilot. Sebelum dipakai semua unit, ganti `api/auth.py` dengan login perusahaan (misalnya Microsoft Entra ID).
Semua pemeriksaan role lewat file tersebut, jadi bagian lain tidak perlu diubah.

## Database migration

Tabel dibuat otomatis saat pertama kali jalan, tetapi kolom baru tidak ditambahkan otomatis.
Pasang Alembic sebelum mengubah tabel di server yang sudah berisi data.

## Hubungan dengan dua sistem lain

Sistem maintenance dan QHSE berdiri sendiri, dengan database dan server masing-masing. Kalau repainting perlu tampil di sistem maintenance, sistem itu bisa membaca `GET /api/alerts` di sini dengan API key ber-role `sistem`. Daftar unit di-import dari `daftar_unit.csv`. Kalau unit bertambah, import ulang file terbarunya.

Ketiga sistem memakai nama paket Python `pbmm` dan perintah `pbmm`. Pasang di virtual environment atau container yang berbeda.

Kalau nanti ingin digabung, salin dari repository lain ke sini: folder modulnya di `src/pbmm/`, isi `configs/` dan `data/templates/`, serta test-nya. Tambahkan juga dependency-nya di `pyproject.toml`. API modul yang terpasang dikenali otomatis. Dashboard tidak ikut tergabung, karena setiap sistem punya antarmuka sendiri. Data di database lama perlu dipindahkan sendiri.
