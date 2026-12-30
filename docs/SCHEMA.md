# Schema

Dibuat dari kode dengan `python scripts/schema.py`. Jangan diubah manual, karena test menolak file yang berbeda dari kode.
Kolom waktu disimpan dalam UTC. Kolom tanggal mengikuti tanggal di lokasi kerja.

## alerts

Pekerjaan atau tindakan aktif, satu PIC per baris. Waktu disimpan dalam UTC.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `key` | VARCHAR(200) | ya |  |
| `module` | VARCHAR(16) | ya |  |
| `rule` | VARCHAR(32) | ya |  |
| `subject` | VARCHAR(64) | ya |  |
| `message` | VARCHAR | ya |  |
| `pic` | VARCHAR(16) | ya |  |
| `source` | VARCHAR | ya |  |
| `status` | VARCHAR(12) | ya |  |
| `created` | DATETIME | ya |  |
| `updated` | DATETIME | ya |  |
| `handled_by` | VARCHAR(64) | tidak |  |
| `note` | VARCHAR | tidak |  |
| `sent` | BOOLEAN | ya |  |
| `resolved` | BOOLEAN | ya |  |

## coating_jobs

Hasil quality check setelah repainting.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `zone` | INTEGER | ya |  |
| `mo_no` | VARCHAR(32) | ya |  |
| `done` | DATE | ya |  |
| `data` | JSON | ya |  |
| `passed` | BOOLEAN | ya |  |
| `findings` | JSON | ya |  |

## corrosion_inspections

Foto inspeksi per zona, usulan model, dan score dari Foreman.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `zone` | INTEGER | ya |  |
| `taken` | DATE | ya |  |
| `hm` | DOUBLE | tidak |  |
| `photo` | VARCHAR | ya |  |
| `sha256` | VARCHAR(64) | ya | unik |
| `qc` | JSON | ya |  |
| `model_version` | VARCHAR(64) | tidak |  |
| `area_pct` | JSON | tidak |  |
| `overlay` | VARCHAR | tidak |  |
| `suggested` | INTEGER | tidak |  |
| `score` | INTEGER | tidak |  |
| `verified_by` | VARCHAR(64) | tidak |  |
| `verified_at` | DATETIME | tidak |  |
| `note` | VARCHAR | tidak |  |

## thickness_readings

Tebal plat dari ultrasonic thickness gauge. Titik yang sama harus diukur ulang di tempat yang sama.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `zone` | INTEGER | ya |  |
| `point` | VARCHAR(32) | ya |  |
| `day` | DATE | ya |  |
| `mm` | DOUBLE | ya |  |
| `by` | VARCHAR(64) | ya |  |

Tidak boleh dobel: `unit`, `zone`, `point`, `day`.

## units

Daftar unit. Kode unit menjadi acuan semua tabel lain.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `code` | VARCHAR(16) | ya | primary key |
| `kind` | VARCHAR(32) | ya |  |
| `model` | VARCHAR(32) | tidak |  |
| `location` | VARCHAR(32) | tidak |  |
| `active` | BOOLEAN | ya |  |
