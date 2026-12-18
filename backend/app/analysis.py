"""Orkestrasi analisis: satukan semua modul menjadi payload API + tabel ekspor (Sel 21-22)."""
import uuid
from datetime import datetime

import numpy as np
import pandas as pd

from .clustering import run_clustering, siapkan_mask
from .config import SKOR_BAIK
from .findings import (
    komentar_tables, rekomendasi_tema, ringkas_tema, saran_per_kelompok,
    temuan_tables, validasi_tables,
)
from .prep import kunci_dosen, pasangan_mirip, prepare
from .stats import aspek_tables, label_q, reliabilitas, ringkas_kelompok, skor_tables
from .topik_csv import load_topik_csv


def _num(v, digits=4):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return round(float(v), digits)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def to_records(df, limit=None):
    if df is None or len(df) == 0:
        return []
    d = df.copy()
    if limit:
        d = d.head(limit)
    for c in d.select_dtypes(include=[float]).columns:
        d[c] = d[c].round(4)
    d = d.where(pd.notna(d), None)
    out = []
    for rec in d.to_dict("records"):
        out.append({k: _num(v) for k, v in rec.items()})
    return out


def analyze_dataframe(raw, cfg, filename="data.csv", is_demo=False):
    ctx = prepare(raw, cfg)
    df, df_a, q = ctx["df"], ctx["df_a"], ctx["q"]
    overview, tabel_dist, tabel_pred, _semua = skor_tables(ctx, cfg)
    aspek, dimensi, banding = aspek_tables(ctx, cfg)
    rel = reliabilitas(ctx)
    ringkasan_mk = ringkas_kelompok(df_a, "mata_kuliah", q, cfg)
    ringkasan_dosen = ringkas_kelompok(df_a, "dosen", q, cfg)
    ringkasan_kelas = ringkas_kelompok(df_a, "kelas", q, cfg)
    ringkasan_mk_dosen = ringkas_kelompok(df_a, ["mata_kuliah", "dosen"], q, cfg)
    ringkasan_semester = (ringkas_kelompok(df_a, "semester", q, cfg)
                          if "semester" in df_a and df_a["semester"].notna().any()
                          else pd.DataFrame())

    kom_info, kata, rendah, daftar_rendah = komentar_tables(ctx, cfg)
    tem_info, seg_all, seg, temuan, aksi, tak_tertangkap = temuan_tables(ctx, cfg, rendah)

    daftar_dosen = sorted(df_a["dosen"].dropna().astype(str).unique()) if "dosen" in df_a else []
    kode_dosen = {n: f"Dosen-{i:03d}" for i, n in enumerate(daftar_dosen, 1)}
    ringkasan_tema = ringkas_tema(temuan, tem_info["komentar_dianalisis"])
    saran_mk = saran_per_kelompok(ctx, temuan, aksi, "mata_kuliah", kode_dosen, cfg)
    saran_dosen = saran_per_kelompok(ctx, temuan, aksi, "dosen", kode_dosen, cfg) \
        if "dosen" in df_a else pd.DataFrame()
    rekomendasi = rekomendasi_tema(temuan)

    tinggi = temuan[temuan["prioritas"] == "Tinggi"].copy() if not temuan.empty else temuan.copy()
    if not tinggi.empty and "dosen" in tinggi:
        tinggi["dosen_anonim"] = tinggi["dosen"].astype("string").map(kode_dosen).fillna("Dosen-tidak-terpetakan")
    elif not tinggi.empty:
        tinggi["dosen_anonim"] = "Tidak tersedia"

    validasi_info, sampel_validasi, validasi_terisi, hasil_uji, detail_uji = validasi_tables(seg_all, temuan, cfg)

    # --- topik komentar: default dari CSV hasil notebook, clustering opsional ---
    topik = load_topik_csv()
    dynamic_topik = False
    df_kom = df_a.loc[df_a["komentar_dipakai"]].copy() if "komentar_dipakai" in df_a else pd.DataFrame()
    if cfg.enable_clustering:
        mask = siapkan_mask(df, kunci_dosen)
        topik_hitung = run_clustering(list(df_kom["komentar"]), list(df_kom["skor"]), mask, cfg)
        if topik_hitung.get("status") == "ok":
            topik = topik_hitung
            topik["sumber"] = "clustering"
            dynamic_topik = True
            keep_pos = topik.pop("keep_positions")
            labels = topik.pop("labels")
            df_kom = df_kom.iloc[keep_pos].copy()
            df_kom["cluster"] = labels
            nama_map = {p["cluster"]: p["nama_topik"] for p in topik["profil"]}
            df_kom["nama_topik"] = df_kom["cluster"].map(nama_map)
        elif topik.get("status") != "ok":
            topik = topik_hitung
            topik["sumber"] = "clustering"
            topik["n_komentar"] = int(len(df_kom))
        else:
            topik = {**topik, "clustering_gagal": topik_hitung.get("alasan", "")}
    if topik.get("status") != "ok":
        topik.setdefault("n_komentar", int(len(df_kom)))

    # --- tabel ekspor (Sel 21) ---
    kolom_data = [c for c in (["id_anonim", "mata_kuliah", "dosen", "semester", "kelas"] + ctx["q_all"]
                              + ["rata_rata", "predikat", "isian_ganda", "ganda_lama", "asal_asalan"])
                  if c in df.columns]
    edom_bersih = df[kolom_data].copy()
    if "komentar" in df_a:
        edom_bersih = edom_bersih.join(df_a[["komentar", "komentar_dipakai"]].reindex(edom_bersih.index), how="left")
    if topik.get("status") == "ok" and dynamic_topik:
        cl = pd.Series(topik["labels"], index=df_kom.index, dtype="float64")
        # cocokkan lewat posisi df_kom (sudah difilter keep) ke index df_a asli:
        edom_bersih["cluster"] = cl.reindex(edom_bersih.index)
        edom_bersih["nama_topik"] = df_kom["nama_topik"].reindex(edom_bersih.index) \
            if "nama_topik" in df_kom else np.nan
    kumpulan_rendah = daftar_rendah.drop(columns=["komentar_tersensor"], errors="ignore").copy()
    if "komentar_tersensor" in daftar_rendah:
        kumpulan_rendah["komentar_tersensor"] = daftar_rendah["komentar_tersensor"]
    profil_topik = pd.DataFrame(topik.get("profil", []))
    evaluasi_topik = topik.get("evaluasi_model") or {
        "model_embedding": topik.get("model_embedding"), "algoritma": "KMeans", "k": cfg.k_topik,
        "seed": cfg.seed, "jumlah_komentar": topik.get("n_komentar"),
        "silhouette_cosine": topik.get("silhouette_cosine"), "ari_rata_rata_antar_seed": topik.get("ari_rata_rata"),
    }
    eval_model = pd.DataFrame([evaluasi_topik]) if topik.get("status") == "ok" else pd.DataFrame()

    temuan_ekspor = temuan.copy()
    if not temuan_ekspor.empty:
        temuan_ekspor = temuan_ekspor.sort_values(
            [c for c in ["prioritas", "rata_rata"] if c in temuan_ekspor])
    tables = {
        "edom_bersih": edom_bersih,
        "hasil_per_aspek": aspek.reset_index(),
        "hasil_per_dimensi": dimensi,
        "hasil_per_mata_kuliah": ringkasan_mk,
        "hasil_per_dosen": ringkasan_dosen,
        "hasil_per_mk_dosen": ringkasan_mk_dosen,
        "hasil_per_kelas": ringkasan_kelas,
        "sensitivitas_data": ctx["sens_data"],
        "isian_skor_rendah": daftar_rendah,
        "pemetaan_nama": ctx["peta"],
        "kata_komentar": kata,
        "saran_keluhan_temuan": temuan_ekspor,
        "saran_keluhan_tema": ringkasan_tema,
        "saran_keluhan_per_mk": saran_mk,
        "saran_keluhan_per_dosen": saran_dosen,
        "rekomendasi_tindak_lanjut": rekomendasi,
        "topik_profil": profil_topik,
        "sampel_validasi": sampel_validasi,
        "sampel_validasi_terisi": validasi_terisi,
        "hasil_uji_kesesuaian_otomatis": hasil_uji,
        "detail_uji_kesesuaian_otomatis": detail_uji,
    }
    if not ringkasan_semester.empty:
        tables["hasil_per_semester"] = ringkasan_semester
    if topik.get("status") == "ok":
        if "cluster" in df_kom.columns:
            tables["topik_komentar"] = df_kom[[c for c in ["id_anonim", "mata_kuliah", "dosen", "rata_rata",
                                                            "komentar", "cluster", "nama_topik"]
                                               if c in df_kom]].copy()
        tables["topik_sensitivitas_k"] = pd.DataFrame(topik.get("sensitivitas_k", []))
        tables["topik_stabilitas_seed"] = pd.DataFrame(topik.get("stabilitas_seed", []))
        tables["topik_komentar_representatif"] = pd.DataFrame(topik.get("representatif_rows", []))
        tables["evaluasi_model"] = eval_model
    if rel.get("q16"):
        tables["kepuasan_umum_q16"] = pd.DataFrame([rel["q16"]])

    # --- payload API ---
    vc_mk = df_a["mata_kuliah"].value_counts() if "mata_kuliah" in df_a else pd.Series(dtype=int)
    # Heatmap MK x aspek (Sel 9): hanya MK dengan isian >= min_isian, urut rata-rata keseluruhan.
    heatmap = {"q": q, "rows": []}
    if "mata_kuliah" in df_a and len(vc_mk):
        mk_ok = vc_mk[vc_mk >= cfg.min_isian].index
        if len(mk_ok):
            hm = df_a[df_a["mata_kuliah"].isin(mk_ok)].groupby("mata_kuliah")[q].mean()
            hm["_rata"] = hm.mean(axis=1)
            hm = hm.sort_values("_rata")
            heatmap["rows"] = [
                {"mata_kuliah": mk, "rata_rata": _num(r["_rata"]),
                 "values": [_num(r[c]) for c in q]}
                for mk, r in hm.iterrows()]
    payload = {
        "job_id": uuid.uuid4().hex,
        "is_demo": is_demo,
        "filename": filename,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "config": {"seed": cfg.seed, "k_topik": cfg.k_topik, "min_isian": cfg.min_isian,
                   "n_boot": cfg.n_boot, "batas_kelengkapan": cfg.batas_kelengkapan,
                   "hapus_isian_ganda": cfg.hapus_isian_ganda, "enable_clustering": cfg.enable_clustering},
        "dataset": {
            "columns": ctx["kualitas_awal"]["columns"],
            "kolom_terdeteksi": {k: v for k, v in ctx["col"].items()},
            "q": q, "q_umum": ctx["q_umum"],
            "nilai_tidak_valid": ctx["kualitas_awal"]["nilai_tidak_valid"],
            "nilai_kosong_total": ctx["kualitas_awal"]["nilai_kosong_total"],
            "kolom_dengan_kosong": ctx["kualitas_awal"]["kolom_dengan_kosong"],
            "duplikat_penuh": ctx["kualitas_awal"]["duplikat_penuh"],
            "spasi_berlebih": ctx["kualitas_awal"]["spasi_berlebih"],
            "nim_multi_nama": ctx["kualitas_awal"]["nim_multi_nama"],
            "warnings_unnamed": ctx["kualitas_awal"]["warnings_unnamed"],
            "beda_rata_rata_asli": ctx["kualitas_awal"]["beda_rata_rata_asli"],
            "beda_predikat_asli": ctx["kualitas_awal"]["beda_predikat_asli"],
        },
        "overview": overview,
        "distribusi_nilai": to_records(tabel_dist),
        "distribusi_predikat": to_records(tabel_pred),
        "kualitas": {
            "isian_ganda_kelompok": int(df["isian_ganda"].sum()),
            "ganda_lama": int(df["ganda_lama"].sum()) if cfg.hapus_isian_ganda else 0,
            "asal_asalan": int(df_a["asal_asalan"].sum()),
            "asal_asalan_persen": round(float(df_a["asal_asalan"].mean() * 100), 1) if len(df_a) else None,
            "semua_lima": int(df_a["semua_lima"].sum()),
            "tidak_lengkap": int((df_a["status_kelengkapan"] == "Tidak Lengkap").sum()),
            "sensitivitas": to_records(ctx["sens_data"]),
        },
        "aspek": to_records(aspek.reset_index()),
        "aspek_banding": banding,
        "dimensi": to_records(dimensi),
        "heatmap": heatmap,
        "reliabilitas": {
            "alpha": rel["alpha"], "n_lengkap": rel["n_lengkap"], "n_butir": rel["n_butir"],
            "q16": rel["q16"],
            "korelasi_butir_total": to_records(rel["korelasi_butir_total"]),
        },
        "per_mk": to_records(ringkasan_mk),
        "per_dosen": to_records(ringkasan_dosen),
        "per_mk_dosen": to_records(ringkasan_mk_dosen),
        "per_kelas": to_records(ringkasan_kelas),
        "per_semester": to_records(ringkasan_semester) if not ringkasan_semester.empty else None,
        "skor_rendah": {
            "jumlah": int(len(daftar_rendah)),
            "persen": round(len(daftar_rendah) / len(df_a) * 100, 1) if len(df_a) else None,
            "tanpa_komentar": int((daftar_rendah["komentar_tersensor"] == "").sum())
            if "komentar_tersensor" in daftar_rendah else 0,
            "batas": SKOR_BAIK,
            "rows": to_records(daftar_rendah),
            "tak_tertangkap_jumlah": int(len(tak_tertangkap)),
            "tak_tertangkap": to_records(tak_tertangkap) if not tak_tertangkap.empty else [],
        },
        "komentar": {**kom_info,
                     "kata_top_frekuensi": to_records(kata.nlargest(20, "frekuensi")) if not kata.empty else [],
                     "kata_top_tfidf": to_records(kata.nlargest(15, "rata_tfidf")) if not kata.empty else []},
        "temuan": {
            **{k: tem_info[k] for k in
               ["klausa_dianalisis", "komentar_dianalisis", "komentar_keluhan", "komentar_saran",
                "persen_keluhan", "persen_saran", "temuan_spesifik", "pertahankan"]},
            "prioritas_distribusi": to_records(tem_info["prioritas_distribusi"]),
            "tema": to_records(ringkasan_tema),
            "prioritas_tinggi": to_records(
                tinggi[[c for c in ["mata_kuliah", "dosen_anonim", "rata_rata", "jenis", "tema",
                                     "n_isian_serupa_mk", "segmen"] if c in tinggi]].head(50))
            if not tinggi.empty else [],
            "rekomendasi": to_records(rekomendasi),
            "per_mk": to_records(saran_mk),
            "per_dosen_anonim": to_records(saran_dosen),
        },
        "validasi": {
            "n_sampel": validasi_info["n_sampel"], "n_terdeteksi": validasi_info["n_terdeteksi"],
            "n_tidak": validasi_info["n_tidak"], "metrik": [
                {"metrik": r["Metrik"], "nilai": _num(r["Nilai"])} for r in validasi_info["metrik"]],
            "confusion": validasi_info["confusion"],
            "sesuai": validasi_info["sesuai"], "tidak_sesuai": validasi_info["tidak_sesuai"],
            "catatan": validasi_info["catatan"],
        },
        "topik": topik,
        "pemetaan": {
            "dosen_tidak_valid": ctx["kualitas_awal"]["dosen_tidak_valid"],
            "mk_kecil": [{"mata_kuliah": k, "jumlah_isian": int(v)} for k, v in vc_mk.items() if v <= 2],
            "mk_mirip": to_records(pasangan_mirip(df_a["mata_kuliah"])) if len(df_a) else [],
            "dosen_mirip": to_records(pasangan_mirip(df_a["dosen"])) if "dosen" in df_a else [],
            "rows": to_records(ctx["peta"]),
        },
        "exports": sorted(tables.keys()),
    }
    ringkasan_txt = build_ringkasan(payload, aspek, dimensi)
    return payload, tables, ringkasan_txt


def build_ringkasan(p, aspek, dimensi) -> str:
    ov = p["overview"]
    L = ["=" * 72, "RINGKASAN AKHIR ANALISIS EDOM", "-" * 72, "", "1. GAMBARAN DATA",
         f"- Jumlah isian analisis: {ov['n_analisis']} dari {ov['n_raw']} baris mentah",
         f"- Jumlah responden unik (pseudonim): {ov['n_mahasiswa']}",
         f"- Jumlah mata kuliah: {ov['n_mata_kuliah']} | Jumlah dosen: {ov['n_dosen']}", "",
         "2. HASIL SKOR EVALUASI",
         f"- Rata-rata keseluruhan: {ov['rata_rata']} dari 5 (CI 95% bootstrap: {ov['ci_bawah']} - {ov['ci_atas']})",
         f"- Median {ov['median']} | SD {ov['sd']}",
         f"- Nilai 5: {ov['persen_nilai_5']}% | nilai 4-5: {ov['persen_nilai_4_5']}% | nilai 1-3: {ov['persen_nilai_1_3']}%"]
    sb = next((r for r in p["distribusi_predikat"] if r["predikat"] == "Sangat Baik"), None)
    if sb:
        L.append(f"- Isian predikat Sangat Baik: {sb['persen']}%")
    L += ["", "3. ASPEK DAN DIMENSI"]
    if not aspek.empty and aspek["rata_rata"].notna().any():
        for lbl, s in [("Tiga terendah", aspek["rata_rata"].nsmallest(3)),
                       ("Tiga tertinggi", aspek["rata_rata"].nlargest(3))]:
            L.append(f"- {lbl}:")
            for qq, vv in s.items():
                L.append(f"  - {label_q(qq, 50)}: {vv:.2f}")
    if not dimensi.empty:
        r = dimensi.loc[dimensi["rata_rata"].idxmin()]
        L.append(f"- Dimensi terendah: {r['dimensi']} ({r['rata_rata']:.2f})")
    rel = p["reliabilitas"]
    L += ["", "4. RELIABILITAS INSTRUMEN",
          f"- Cronbach's Alpha: {rel['alpha']} (n lengkap={rel['n_lengkap']}, butir={rel['n_butir']})"]
    if rel.get("q16"):
        L.append(f"- Q16 rata-rata: {rel['q16']['rata_rata']}; korelasi Spearman dgn skor: {rel['q16']['korelasi_spearman_dengan_skor']}")
    t = p["temuan"]
    L += ["", "5. ANALISIS SARAN DAN KELUHAN (BERBASIS ATURAN KATA KUNCI)",
          f"- Komentar dianalisis: {t['komentar_dianalisis']}",
          f"- Memuat keluhan: {t['komentar_keluhan']} | Memuat saran: {t['komentar_saran']}",
          f"- Temuan spesifik: {t['temuan_spesifik']} | Prioritas tinggi: "
          f"{next((r['jumlah_klausa'] for r in t['prioritas_distribusi'] if r['prioritas'] == 'Tinggi'), 0)} klausa"]
    if t["tema"]:
        top = sorted(t["tema"], key=lambda r: -(r.get("komentar_keluhan") or 0))[:3]
        L.append("- Tema keluhan terbanyak: " + "; ".join(f"{r['tema']} ({r['komentar_keluhan']})" for r in top))
    topik = p["topik"]
    L += ["", "6. CLUSTERING KOMENTAR"]
    if topik.get("status") == "ok":
        L += [f"- Model: {topik['model_embedding']} | K={topik['k']} | n={topik['n_komentar']}",
              f"- Silhouette cosine: {topik['silhouette_cosine']}", f"- Rata-rata ARI antar seed: {topik['ari_rata_rata']}"]
    else:
        L.append(f"- Tidak dijalankan: {topik.get('alasan')}")

    L += ["", "7. PEMERIKSAAN KESESUAIAN KLASIFIKASI",
          f"- Sampel: {p['validasi']['n_sampel']} | Sesuai: {p['validasi']['sesuai']} | Tidak sesuai: {p['validasi']['tidak_sesuai']}",
          "- Angka uji kesesuaian adalah kesesuaian antaraturan otomatis, BUKAN validasi manusia.",
          "", "8. KETERBATASAN",
          "- Kelompok kecil bersifat indikatif; hasil per dosen bukan peringkat kinerja.",
          "- Hasil clustering adalah kelompok kemiripan, bukan kategori tervalidasi.",
          "- Hasil bersifat deskriptif dan tidak membuktikan sebab-akibat.",
          "- Periksa penyeragaman nama dan komentar tersensor sebelum membagikan berkas."]
    return "\n".join(L) + "\n"
