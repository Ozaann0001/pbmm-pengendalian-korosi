"""Corrosion score: usulan dari luas area, quality check coating, dan konsistensi antar penilai."""

from ..core import config


def suggest(area_pct: dict[str, float]) -> int:
    """Score usulan dari persen area tiap kelas. Score 1 (cat pudar) hanya bisa diberikan Foreman."""
    seg = config.load("corrosion")["segmentation"]
    hits = [seg["score_by_class"][c] for c, limit in seg["min_area_pct"].items() if area_pct.get(c, 0) >= limit]
    return max(hits, default=0)


def action(score: int) -> dict:
    return config.load("corrosion")["scores"][score]


def zone_name(zone: int) -> str:
    for z in config.load("corrosion")["zones"]:
        if z["id"] == zone:
            return z["name"]
    raise ValueError(f"Zona {zone} tidak ada. Pakai 1 sampai 6.")


def coating_qc(data: dict) -> list[str]:
    """Daftar temuan. Kosong berarti lolos. Hasil ukur yang tidak diisi dihitung sebagai temuan."""
    r = config.load("corrosion")["coating_qc"]
    out = []

    def need(key: str, label: str):
        if data.get(key) is None:
            out.append(f"{label} belum diisi")
        return data.get(key)

    if (t := need("plate_temp_c", "Suhu plat")) is not None and not r["plate_temp_c"][0] <= t <= r["plate_temp_c"][1]:
        out.append(f"Suhu plat {t:g} °C di luar {r['plate_temp_c'][0]} sampai {r['plate_temp_c'][1]} °C")
    if (v := need("salt_mg_m2", "Salt test")) is not None and v > r["max_salt_mg_m2"]:
        out.append(f"Garam {v:g} mg/m² di atas {r['max_salt_mg_m2']} mg/m²")
    if (v := need("rh_pct", "RH")) is not None and r["max_rh_pct"] is not None and v > r["max_rh_pct"]:
        out.append(f"RH {v:g}% di atas {r['max_rh_pct']}%")
    if (v := need("primer_dry_hours", "Lama kering primer")) is not None and v < r["primer_dry_hours"]:
        out.append(f"Primer baru kering {v:g} jam, WI meminta sekitar {r['primer_dry_hours']} jam")
    if data.get("bubbles") is None:
        out.append("Cek gelembung belum diisi")
    elif data["bubbles"]:
        out.append("Ada gelembung di lapisan cat")
    dft = data.get("dft_um") or []
    if len(dft) < r["min_dft_readings"]:
        out.append(f"DFT baru {len(dft)} titik, minimal {r['min_dft_readings']}")
    if dft and r["dft_min_um"] is not None and min(dft) < r["dft_min_um"]:
        out.append(f"DFT terendah {min(dft):g} µm di bawah {r['dft_min_um']} µm")
    if dft and r["dft_max_um"] is not None and max(dft) > r["dft_max_um"]:
        out.append(f"DFT tertinggi {max(dft):g} µm di atas {r['dft_max_um']} µm")
    if not data.get("after_photo"):
        out.append("Foto after belum ada")
    return out


def agreement(a: list[int], b: list[int]) -> dict:
    """Konsistensi dua penilai: persen sama persis dan weighted kappa kuadratik."""
    if len(a) != len(b) or not a:
        raise ValueError("Jumlah score kedua penilai harus sama dan tidak kosong")
    n = len(a)
    same = sum(x == y for x, y in zip(a, b, strict=True)) / n
    observed = sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) / n
    expected = sum((x - y) ** 2 for x in a for y in b) / n**2
    kappa = None if expected == 0 else 1 - observed / expected
    target = config.load("corrosion")["agreement"]["target_exact"]
    return {"n": n, "sama_persis": same, "weighted_kappa": kappa, "lolos": same >= target}
