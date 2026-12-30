# Model training

Sistem tetap jalan tanpa model ini. Foreman mengisi score langsung.

## Komputer untuk latihan

GPU NVIDIA dengan memori 12 GB atau lebih (usulan), Linux atau Windows dengan WSL2, disk kosong 100 GB.
Pasang PyTorch sesuai versi CUDA dari [pytorch.org](https://pytorch.org/get-started/locally/), lalu:

```bash
pip install -c requirements.lock -e ".[train,dev]"
python -c "import torch; print(torch.cuda.is_available())"     # harus True
```

Kalau memori GPU habis, kecilkan `--batch` menjadi setengahnya.

## Model segmentasi korosi

### Langkah

```bash
# Uji alur, sekitar 5 menit di laptop
python -m pbmm.corrosion.dataset synthetic --out datasets/uji --n 160 --size 192
python -m pbmm.corrosion.train --data datasets/uji --out runs/uji/korosi.onnx --data-source sintetis \
    --backbone mobilenet --no-pretrained --size 192 --epochs 12 --lr 0.002

# Tahap A, latihan awal dengan dataset publik Virginia Tech (doi 10.7294/16624663)
python -m pbmm.corrosion.dataset vt --images downloads/images --masks downloads/masks --out datasets/vt
python -m pbmm.corrosion.train --data datasets/vt --out runs/vt/korosi.onnx --data-source publik

# Tahap B, lanjut dengan foto PBMM
python -m pbmm.corrosion.dataset build --manifest data/korosi/manifest.csv --out datasets/pbmm
python -m pbmm.corrosion.train --data datasets/pbmm --out models/corrosion.onnx --data-source pbmm \
    --init runs/vt/korosi.pt --lr 0.0001
```

Dataset Virginia Tech berisi foto jembatan, bukan alat berat. Kelasnya dipetakan: Fair menjadi `cat_rusak`, Poor menjadi `karat_permukaan`, Severe menjadi `karat_berat`. Pemetaan ini perkiraan, jadi hanya untuk latihan awal.
Situsnya tidak bisa dibuka saat paket ini disusun. Cek lisensi dan susunan foldernya di halaman download.

### Bandingkan DeepLabV3+ dan U-Net

```bash
python -m pbmm.corrosion.train --data datasets/pbmm --out runs/deeplab.onnx --data-source pbmm --arch deeplabv3plus
python -m pbmm.corrosion.train --data datasets/pbmm --out runs/unet.onnx --data-source pbmm --arch unet
python -m pbmm.corrosion.compare runs/deeplab.json runs/unet.json
```

Keduanya memakai encoder ResNet dan bentuk hasil yang sama. Salin model terbaik beserta file `.json`-nya ke `models/corrosion.onnx` dan `models/corrosion.json`. Dashboard tidak perlu diubah.
`compare` menolak model yang diuji dengan foto berbeda. Urutannya memakai F1 `karat_berat`.

Hasil uji alur dengan 84 gambar buatan untuk latihan dan 18 untuk uji (ResNet-50, 12 epoch, 192 piksel): F1 `karat_berat` U-Net 0,90 dan DeepLabV3+ 0,88. Selisihnya kecil dan gambarnya buatan, jadi belum menentukan model mana yang dipakai.

YOLOv8 tidak dibuat untuk korosi. Foto diambil dekat per zona, jadi tidak ada panel yang perlu dicari lebih dulu, dan score membutuhkan persen luas karat yang sudah dihasilkan model segmentasi. Lisensinya juga AGPL-3.0.

### Cara membaca hasil

Buka file `.json` di samping model. Lihat `uji.per_kelas`, bukan angka gabungan.
`karat_berat` paling penting, karena kalau terlewat unit bisa dipakai padahal strukturnya perlu dicek.

Setelah F1 terlihat cukup, bandingkan score usulan dengan score Foreman lewat fungsi `agreement` di `corrosion/score.py`. Target usulan: sama di minimal 8 dari 10 foto.

### Hasil uji alur

112 gambar buatan untuk latihan dan 24 untuk uji: F1 kerusakan 0,87. Angka ini hanya membuktikan alurnya jalan.
Pada foto panel nyata, model yang sama menandai hampir seluruh panel sebagai `cat_rusak`. Karena itu aplikasi menolak model berlabel `sintetis`.

## Physics-informed model untuk laju korosi

`rate_model.py` memakai rumus tebal = tebal awal - A x waktu^n. Nilai A, n, dan tebal awal dipelajari dari pengukuran ultrasonic. Rumusnya menjamin plat tidak pernah menebal.

- Perkiraan awal A adalah 80 sampai 700 µm di tahun pertama, yaitu baja karbon kategori C5 sampai CX di ISO 9223. Angka ini dikutip dari [Materials 2021, 14(18), 5219](https://pmc.ncbi.nlm.nih.gov/articles/PMC8467660/table/materials-14-05219-t001). Rentang n 0,3 sampai 1 adalah usulan.
- Titik yang datanya sedikit belajar dari titik lain di armada.
- Butuh minimal dua pengukuran di titik yang sama dengan jarak 90 hari. Sebelum itu tidak ada angka yang ditampilkan.
- Setelah 10 titik punya tiga pengukuran, model menebak pengukuran terakhir dan dibandingkan dengan garis lurus. Hasilnya tertulis di dashboard.
- Pakai hanya untuk plat yang catnya sudah rusak. Keausan karena gesekan batu bara belum ikut dihitung.
- Isi tebal minimum per zona di `thickness.minimum_mm`. Tanpa nilai itu, tanggal batas tidak dihitung.

Uji dengan data buatan membuktikan rumusnya terhitung benar. Ketepatannya untuk unit PBMM belum diketahui.

## Latih ulang

Latih ulang kalau ada jenis unit, warna cat, atau kondisi cahaya baru, atau kalau koreksi dari Foreman bertambah banyak.
Foto uji tidak boleh berubah saat membandingkan model lama dan baru. Pakai model baru hanya kalau hasilnya lebih baik di foto uji yang sama.
