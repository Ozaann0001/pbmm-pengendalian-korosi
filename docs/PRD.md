# PRD: Pengendalian Korosi

## Masalah

Kondisi cat dinilai berbeda oleh setiap orang, dan repainting menunggu sampai karatnya terlihat jelas.

## Tujuan

Setiap unit punya score per zona dengan ukuran yang sama, dan zona yang paling perlu ditangani terlihat lebih dulu.

## Pengguna

| Peran | Kebutuhan utama |
|---|---|
| Mekanik | Memotret enam zona dengan HP di samping unit |
| Foreman | Memberi score dan mengisi quality check coating |
| Planner | Membuat MO repainting dari score yang sudah diverifikasi |

## Fitur dan contoh

Nilai mengikuti konfigurasi contoh di repository.

| Fitur | Input | Output yang benar |
|---|---|---|
| Cek foto | Foto lebih kecil dari 1280 x 720 | Ditolak dengan alasannya, Mekanik memotret ulang |
| Score | Foreman memberi score 2 | Usulan MO repainting ke Planner |
| Score | Model mengusulkan score, Foreman belum mengecek | Belum ada usulan MO |
| Coating | Salt test 21 mg/m² dengan batas 20 | Belum lolos, dan butir yang gagal disebutkan |
| Coating | Kurang dari 5 titik DFT | Belum lolos |
| Tebal plat | Pengukuran di titik yang sama belum cukup | Alasan ditampilkan, tanpa angka perkiraan |

## Di luar cakupan

- Memberi score akhir tanpa Foreman.
- Menilai kekuatan struktur dari foto. Score 4 meminta pengecekan langsung.
- Menetapkan tebal minimum plat. Nilainya datang dari SPV atau manual unit.

## Diterima kalau

- Semua test lolos dan setiap contoh di atas berlaku.
- Score model sama dengan Foreman di minimal 8 dari 10 foto lapangan. Target ini masih usulan.
