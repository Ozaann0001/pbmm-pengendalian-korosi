# PBMM Pengendalian Korosi

**Karat ditangani saat masih di cat, bukan setelah platnya tipis.** Mekanik memotret enam zona unit dengan HP, Foreman memberi score, dan sistem mengusulkan repainting yang paling perlu didahulukan.

[![ci](https://github.com/Ozaann0001/pbmm-pengendalian-korosi/actions/workflows/ci.yml/badge.svg)](https://github.com/Ozaann0001/pbmm-pengendalian-korosi/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![PostgreSQL 16](https://img.shields.io/badge/database-PostgreSQL%2016-4169e1)

![Bulldozer dengan enam zona dan warna corrosion score 0 sampai 4](docs/images/six-zones.svg)

## Background

Alat berat yang bekerja di laut terkena garam setiap hari. Tanpa catatan yang seragam, kondisi cat dinilai berbeda oleh setiap orang dan repainting menunggu sampai karatnya terlihat jelas. Sistem ini memakai zona, score, dan tindakan yang sama untuk semua unit.

## Features

| Fitur | Penjelasan |
|---|---|
| Inspeksi dengan HP | Foto yang buram, gelap, atau terlalu kecil langsung ditolak dengan alasannya |
| Corrosion score 0 sampai 4 | Setiap score punya tanda, tindakan, dan PIC. Keputusan akhir ada di Foreman |
| Segmentasi karat | DeepLabV3+ dan U-Net mengukur persen area karat, lalu mengusulkan score |
| Laju korosi | Model berbasis fisika (tebal = tebal awal - A x waktu^n) dengan perkiraan awal dari ISO 9223 |
| Quality check coating | Suhu plat, garam, RH, waktu kering primer, gelembung, dan DFT |

## How it works

```mermaid
flowchart LR
  F[Foto enam zona] --> Q{Foto layak?}
  Q -- Tidak --> F
  Q -- Ya --> S[Model mengusulkan score]
  S --> V[Foreman menentukan score]
  V --> A{Score 2 ke atas?}
  A -- Ya --> M[Usulan MO repainting]
  M --> C[Quality check coating]
  C --> D[Zona selesai]
  A -- Tidak --> D
```

## Screenshots

<table><tr><td width="68%"><img src="docs/images/unit.png" alt="Halaman Unit di laptop"></td><td><img src="docs/images/unit-mobile.png" alt="Halaman Unit di HP"></td></tr></table>

Kode unit di gambar disamarkan. Isi tiap halaman dijelaskan di [docs/USER_INTERFACE.md](docs/USER_INTERFACE.md).

## Getting started

Butuh Python 3.12 atau lebih baru.

```bash
git clone https://github.com/Ozaann0001/pbmm-pengendalian-korosi.git
cd pbmm-pengendalian-korosi
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -c requirements.lock -e ".[dev]"
pytest -q

pbmm init
PBMM_DEV=1 uvicorn pbmm.api.app:app --port 8002
```

Buka http://localhost:8002. Dashboard masih kosong sampai datanya dimuat.
`PBMM_DEV=1` membuka semua akses tanpa API key, jadi pakai hanya di laptop developer.
Di PowerShell, jalankan `$env:PBMM_DEV=1` lebih dulu, lalu perintah `uvicorn` tanpa awalan itu.

### Memuat data asli

Repository ini tidak berisi data perusahaan. Data dan konfigurasi asli dikirim terpisah lewat paket serah terima internal.

1. Salin isi folder `03_Data_PBMM` dari paket ke folder `data`. Semua isinya selain `data/templates` diabaikan git.
2. Arahkan aplikasi ke konfigurasi asli: `export PBMM_CONFIGS=data/configs`.
3. Muat datanya:

```bash
pbmm import-units data/daftar_unit.csv
pbmm run-rules
```

## Deployment

```bash
cp .env.example .env          # isi POSTGRES_PASSWORD, PBMM_API_KEYS, dan CONFIG_DIR=./data/configs
docker compose up -d --build
docker compose ps             # web harus healthy
```

Aplikasi hanya terbuka di `127.0.0.1:8002`. Pasang reverse proxy HTTPS di depannya. Backup dan restore ada di [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Commands

| Command | Kegunaan |
|---|---|
| `pbmm import-units file.csv` | Tambah atau perbarui daftar unit |
| `pbmm run-rules` | Hitung ulang usulan tindakan |
| `python -m pbmm.corrosion.dataset --help` | Siapkan data latih |
| `python -m pbmm.corrosion.train --help` | Latih DeepLabV3+ atau U-Net |
| `python -m pbmm.corrosion.compare a.json b.json` | Pilih model dari hasil uji |

## Status

| Bagian | Kondisi sekarang |
|---|---|
| Foto, score, verifikasi, dan coating | Bisa dipakai tanpa model. Foreman mengisi score langsung |
| Model segmentasi | Baru diuji dengan gambar buatan. Aplikasi menolak model itu untuk unit nyata |
| Laju korosi | Kode siap. Butuh dua kali pengukuran tebal plat di titik yang sama |
| Batas DFT dan RH | Masih kosong. Isi dari data sheet cat |

## Documentation

| Dokumen | Isi |
|---|---|
| [PRD](docs/PRD.md) | Tujuan, pengguna, contoh input dan output, serta batas cakupan |
| [SCHEMA](docs/SCHEMA.md) | Semua tabel dan kolom database |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Arsitektur dan struktur project |
| [USER_INTERFACE](docs/USER_INTERFACE.md) | Isi dan pengguna tiap halaman |
| [API](docs/API.md) | Daftar endpoint dan role yang boleh memakainya |
| [MODEL_TRAINING](docs/MODEL_TRAINING.md) | Latihan model dan laju korosi |
| [LABELING_GUIDE](docs/LABELING_GUIDE.md) | Cara memberi label foto |
| [OPERATIONS](docs/OPERATIONS.md) | Operasi harian, backup, dan restore |
| [LICENSES](docs/LICENSES.md) | Lisensi kode dan komponen |

Cara ikut mengembangkan ada di [CONTRIBUTING.md](CONTRIBUTING.md), pelaporan vulnerability di [SECURITY.md](SECURITY.md), dan riwayat perubahan di [CHANGELOG.md](CHANGELOG.md).

## Related repositories

Setiap sistem berdiri sendiri, dengan database dan dashboard sendiri.

- [PBMM Sistem Maintenance](https://github.com/Ozaann0001/pbmm-sistem-maintenance)
- [PBMM Computer Vision QHSE](https://github.com/Ozaann0001/pbmm-computer-vision-qhse)

## License

Belum ada lisensi terbuka untuk kode di repository ini. Kode boleh dibaca, tetapi pemakaian di luar perusahaan perlu izin pemiliknya. Komponen pihak ketiga mengikuti lisensinya masing-masing, lihat [docs/LICENSES.md](docs/LICENSES.md).
