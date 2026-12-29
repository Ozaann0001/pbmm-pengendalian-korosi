# API

Kirim kunci akses di header `X-API-Key`. Peran `admin` boleh memakai semua endpoint. Skema lengkapnya ada di `/docs` kalau aplikasi dijalankan dengan `PBMM_DEV=1`.

```bash
curl -H "X-API-Key: $KUNCI" http://localhost:8002/api/alerts
```

| Metode | Alamat | Isi | Peran |
|---|---|---|---|
| GET | `/api/health` | Cek aplikasi hidup | terbuka |
| GET | `/api/me` | Nama dan peran pemilik kunci | semua yang masuk |
| GET | `/api/units` | Daftar unit aktif | semua yang masuk |
| GET | `/api/alerts` | Daftar alert | semua yang masuk |
| POST | `/api/alerts/{alert_id}` | Tindak lanjuti atau tutup alert | mekanik, foreman, planner, spv, qhse |
| POST | `/api/rules/run` | Hitung ulang alert | planner, spv, sistem |
| GET | `/api/corrosion/config` | Zona, score, dan batas | semua yang masuk |
| GET | `/api/corrosion/inspections` | Foto terakhir tiap zona | semua yang masuk |
| GET | `/api/corrosion/history/{unit}` | Semua foto satu unit | semua yang masuk |
| POST | `/api/corrosion/inspections` | Kirim foto inspeksi | mekanik, foreman |
| POST | `/api/corrosion/inspections/{row_id}/verify` | Tentukan score | foreman |
| POST | `/api/corrosion/coatings` | Isi quality check coating | foreman, planner |
| GET | `/api/corrosion/coatings` | Daftar quality check coating | semua yang masuk |
| POST | `/api/corrosion/thickness` | Isi tebal plat | mekanik, foreman |
| GET | `/api/corrosion/thickness/{unit}` | Tebal plat dan perkiraan laju korosi | semua yang masuk |
| GET | `/api/images/photo/{row_id}` | Foto inspeksi | semua yang masuk |
| GET | `/api/images/map/{row_id}` | Peta kerusakan | semua yang masuk |

| Kode | Arti |
|---|---|
| 401 | Kunci tidak ada atau salah |
| 403 | Peran tidak boleh memakai endpoint ini |
| 404 | Data tidak ditemukan |
| 422 | Isian tidak valid |
