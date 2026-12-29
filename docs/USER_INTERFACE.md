# User interface

Dashboard ini dibuat untuk dipakai dengan HP di samping unit. Tombolnya besar, menunya di bawah layar, dan foto langsung diperiksa saat dikirim. Halaman Verifikasi menampilkan foto asli dan peta kerusakan bergantian, mengikuti gambar Base dan Overlay di dokumentasi [corrosion_cs_classification](https://github.com/beric7/corrosion_cs_classification).

## Halaman

| Halaman | Dipakai oleh | Isi |
|---|---|---|
| Unit | Mekanik | Gambar bulldozer atau wheel loader dengan enam zona. Tekan zona, lalu ambil foto. Foto yang buram, gelap, terlalu terang, atau terlalu kecil langsung ditolak dengan alasannya. Di bawahnya ada isian tebal plat dan perkiraan laju korosi per titik |
| Verifikasi | Foreman | Satu foto per layar dengan lima pilihan score. Setiap pilihan menyebut tanda, tindakan, dan PIC |
| Armada | Planner, SPV | Tabel semua unit dan enam zona. Warna dan angka menunjukkan score |
| Coating | Foreman | Checklist setelah repainting. Setiap nilai langsung ditandai lolos atau belum |
| Tindakan | Planner, Foreman | Usulan MO dari score yang sudah diverifikasi |

![Halaman Coating](images/coating.png)

## Aturan tampilan

- Warna score berurutan dari kuning cat (0) sampai cokelat karat (4). Angkanya selalu ditulis, jadi tetap terbaca oleh orang yang sulit membedakan warna.
- Peta kerusakan dan usulan score hanya muncul kalau model yang dilatih dengan foto nyata sudah dipasang.
- Bentuk zona ada di `DRAW` di `app.js`. Tambah satu gambar kalau ada jenis unit baru.
- Huruf: Barlow, yang bentuknya mirip huruf di rambu dan pelat.

## Mengubah tampilan

| File di `src/pbmm/api/static` | Isi |
|---|---|
| `index.html` | Kerangka halaman dan form masuk |
| `app.js` | Semua halaman. Daftarnya ada di `PAGES` |
| `style.css` | Warna dan tata letak. Warna utama ada di `:root` |
| `ui.js` | Akses API, format angka, dan dialog |

Tidak ada proses build. Simpan file, lalu muat ulang browser. Tombol yang tidak boleh dipakai suatu role disembunyikan atau dimatikan, dan server tetap memeriksa ulang perannya.
