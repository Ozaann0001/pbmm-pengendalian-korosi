# Panduan label foto

## Korosi

Alat: LabelMe. Bentuk: polygon. Simpan satu file JSON untuk tiap foto.

| Nama label | Kapan dipakai |
|---|---|
| `cat_rusak` | Cat retak, menggelembung, atau terkelupas, belum ada karat |
| `karat_permukaan` | Bercak cokelat atau karat tipis di permukaan |
| `karat_berat` | Karat tebal berlapis, lubang, atau pelat menipis |

- Area yang tidak diberi label dianggap `baik`. Jadi semua kerusakan yang terlihat harus ditandai.
- Lumpur, batu bara, oli, dan bayangan bukan karat. Biarkan tanpa label. Foto seperti ini perlu ikut dilatih supaya model tidak keliru.
- Kalau dua kelas menumpuk, kelas yang lebih parah yang dipakai.
- Foto diambil setelah washing, 1 sampai 2 meter dari panel, minimal 1280 × 720. Jangan memakai foto yang dikirim lewat WhatsApp karena ukurannya mengecil.
- Dua orang memberi label pada 30 foto yang sama. Kalau hasilnya sering berbeda, perjelas contoh di atas sebelum melanjutkan.

Isi `manifest.csv` dengan kolom `image,label,unit`. Kolom unit wajib benar karena data dibagi per unit.

## Foto uji

Pisahkan foto uji sejak awal dan jangan pernah dipakai untuk latihan. Kalau foto uji ikut dilatih, nilai mAP dan F1 akan terlihat tinggi padahal model belum tentu bagus.
