"""Statistik skor: bootstrap cluster, per aspek/dimensi, reliabilitas, per kelompok (Sel 7-10)."""
import textwrap

import numpy as np
import pandas as pd

from .config import DIMENSI, SKOR_SANGAT_BAIK, TEKS_PERTANYAAN
from .prep import URUTAN_PREDIKAT, predikat


def label_q(q, lebar=60):
    t = TEKS_PERTANYAAN.get(q, "").strip()
    return q if not t else f"{q}. " + textwrap.shorten(t, lebar, placeholder="…")


def pendekkan(s, n=45):
    return textwrap.shorten(str(s), n, placeholder="…")


def boot_cluster(data, cols, B=1000, seed=42):
    """Bootstrap rata-rata dengan resampling mahasiswa (id_anonim). -> (ci [2 x len], matriks [B x len])."""
    cols = list(cols)
    if data is None or len(data) == 0 or "id_anonim" not in data:
        return np.full((2, len(cols)), np.nan), np.full((max(B, 1), len(cols)), np.nan)
    ids, inv = np.unique(data["id_anonim"].values, return_inverse=True)
    n = len(ids)
    v = data[cols].to_numpy(float)
    ok = ~np.isnan(v)
    S = np.zeros((n, len(cols)))
    C = np.zeros((n, len(cols)))
    np.add.at(S, inv, np.nan_to_num(v))
    np.add.at(C, inv, ok.astype(float))
    w = np.random.default_rng(seed).multinomial(n, np.ones(n) / n, size=B)
    m = (w @ S) / np.maximum(w @ C, 1)
    return np.percentile(m, [2.5, 97.5], axis=0), m


def skor_tables(ctx, cfg):
    df_a, q = ctx["df_a"], ctx["q"]
    semua = df_a[q].stack().dropna()
    dist = semua.value_counts().reindex([1, 2, 3, 4, 5], fill_value=0)
    tabel_dist = pd.DataFrame({
        "nilai": dist.index.astype(int),
        "jumlah": dist.values,
        "persen": (dist / max(dist.sum(), 1) * 100).round(2).values,
    })
    tabel_pred = df_a["predikat"].value_counts().reindex(URUTAN_PREDIKAT, fill_value=0).to_frame("jumlah_isian")
    tabel_pred = tabel_pred.reset_index().rename(columns={"index": "predikat"})
    tabel_pred["persen"] = (tabel_pred["jumlah_isian"] / max(tabel_pred["jumlah_isian"].sum(), 1) * 100).round(2)

    ci_total, _ = boot_cluster(df_a, ["skor"], B=cfg.n_boot, seed=cfg.seed)
    overview = {
        "n_raw": int(len(ctx["df"])), "n_analisis": int(len(df_a)),
        "n_mahasiswa": int(df_a["id_anonim"].nunique()),
        "n_mata_kuliah": int(df_a["mata_kuliah"].nunique()) if "mata_kuliah" in df_a else 0,
        "n_dosen": int(df_a["dosen"].nunique()) if "dosen" in df_a else 0,
        "n_jawaban": int(len(semua)), "n_butir": len(q),
        "rata_rata": round(float(semua.mean()), 4) if len(semua) else None,
        "ci_bawah": round(float(ci_total[0, 0]), 4), "ci_atas": round(float(ci_total[1, 0]), 4),
        "median": float(semua.median()) if len(semua) else None,
        "sd": round(float(semua.std()), 4) if len(semua) > 1 else None,
        "persen_nilai_5": round(float((semua == 5).mean() * 100), 1) if len(semua) else None,
        "persen_nilai_4_5": round(float(semua.isin([4, 5]).mean() * 100), 1) if len(semua) else None,
        "persen_nilai_1_3": round(float((semua <= 3).mean() * 100), 1) if len(semua) else None,
    }
    per_mhs = df_a.groupby("id_anonim").size()
    overview["per_mahasiswa"] = {
        "median": float(per_mhs.median()) if len(per_mhs) else None,
        "min": int(per_mhs.min()) if len(per_mhs) else None,
        "maks": int(per_mhs.max()) if len(per_mhs) else None,
    }
    return overview, tabel_dist, tabel_pred, semua


def aspek_tables(ctx, cfg):
    df_a, q = ctx["df_a"], ctx["q"]
    ci_q, m_q = boot_cluster(df_a, q, B=cfg.n_boot, seed=cfg.seed)
    n_q = df_a[q].count()
    aspek = pd.DataFrame({
        "teks_pertanyaan": [TEKS_PERTANYAAN.get(x, "") for x in q],
        "n_jawaban": n_q.values,
        "rata_rata": df_a[q].mean().values,
        "ci_bawah": ci_q[0], "ci_atas": ci_q[1],
        "median": df_a[q].median().values,
        "sd": df_a[q].std().values,
        "persen_nilai_5": (df_a[q].eq(5).sum() / n_q.replace(0, np.nan) * 100).values,
        "persen_nilai_4_5": (df_a[q].ge(4).sum() / n_q.replace(0, np.nan) * 100).values,
        "persen_nilai_1_3": (df_a[q].le(3).sum() / n_q.replace(0, np.nan) * 100).values,
    }, index=q)
    aspek["predikat"] = aspek["rata_rata"].map(predikat)
    aspek["peringkat_aspek"] = aspek["rata_rata"].rank(ascending=False, method="min").astype(int)
    aspek.index.name = "pertanyaan"

    i_max = int(np.nanargmax(aspek["rata_rata"].values)) if aspek["rata_rata"].notna().any() else 0
    i_min = int(np.nanargmin(aspek["rata_rata"].values)) if aspek["rata_rata"].notna().any() else 0
    d = m_q[:, i_max] - m_q[:, i_min]
    lo, hi = np.percentile(d, [2.5, 97.5])
    banding = {
        "tertinggi": {"q": q[i_max], "rata_rata": round(float(aspek["rata_rata"].iloc[i_max]), 4)},
        "terendah": {"q": q[i_min], "rata_rata": round(float(aspek["rata_rata"].iloc[i_min]), 4)},
        "selisih": round(float(aspek["rata_rata"].iloc[i_max] - aspek["rata_rata"].iloc[i_min]), 4),
        "ci_bawah": round(float(lo), 4), "ci_atas": round(float(hi), 4),
        "jelas": bool(lo > 0),
        "tiga_terendah": [f"{label_q(x, 50)} ({aspek.loc[x, 'rata_rata']:.2f})"
                         for x in aspek["rata_rata"].nsmallest(3).index],
        "tiga_tertinggi": [f"{label_q(x, 50)} ({aspek.loc[x, 'rata_rata']:.2f})"
                          for x in aspek["rata_rata"].nlargest(3).index],
    }

    dim_cols = []
    dimensi_rows = []
    for nm, qs in DIMENSI.items():
        qs = [x for x in qs if x in q]
        if qs:
            df_a["dim_" + nm] = df_a[qs].mean(axis=1)
            dim_cols.append("dim_" + nm)
            dimensi_rows.append((nm, ", ".join(qs)))
    if dim_cols:
        ci_d, _ = boot_cluster(df_a, dim_cols, B=cfg.n_boot, seed=cfg.seed)
        dimensi = pd.DataFrame({
            "dimensi": [r[0] for r in dimensi_rows], "butir": [r[1] for r in dimensi_rows],
            "rata_rata": df_a[dim_cols].mean().values, "ci_bawah": ci_d[0], "ci_atas": ci_d[1],
        })
        dimensi["predikat"] = dimensi["rata_rata"].map(predikat)
        dimensi = dimensi.sort_values("rata_rata").reset_index(drop=True)
    else:
        dimensi = pd.DataFrame(columns=["dimensi", "butir", "rata_rata", "ci_bawah", "ci_atas", "predikat"])
    return aspek, dimensi, banding


def reliabilitas(ctx):
    df_a, q, q_umum = ctx["df_a"], ctx["q"], ctx["q_umum"]
    lengkap = df_a[q].dropna()
    alpha, reliab = np.nan, pd.DataFrame()
    if lengkap.shape[1] >= 2 and len(lengkap) >= 2:
        vt = lengkap.sum(axis=1).var(ddof=1)
        if vt > 0:
            alpha = lengkap.shape[1] / (lengkap.shape[1] - 1) * (1 - lengkap.var(ddof=1).sum() / vt)
        reliab = pd.DataFrame({"korelasi_butir_total": {
            x: lengkap[x].corr(lengkap.drop(columns=x).sum(axis=1)) for x in q}}).round(3)
    ringkas_q16 = None
    if q_umum and "skor" in df_a:
        q16 = df_a[q_umum].dropna()
        if len(q16) > 0:
            pas = df_a[[q_umum, "skor"]].dropna()
            rho = pas.corr(method="spearman").iloc[0, 1] if len(pas) >= 2 else np.nan
            ringkas_q16 = {
                "q": q_umum, "n": int(len(q16)),
                "rata_rata": round(float(q16.mean()), 2),
                "persen_4_5": round(float(q16.ge(4).mean() * 100), 1),
                "persen_1_3": round(float(q16.le(3).mean() * 100), 1),
                "korelasi_spearman_dengan_skor": round(float(rho), 3) if pd.notna(rho) else None,
            }
    return {
        "alpha": round(float(alpha), 4) if pd.notna(alpha) else None,
        "n_lengkap": int(len(lengkap)), "n_butir": int(lengkap.shape[1]),
        "korelasi_butir_total": reliab.reset_index().rename(columns={"index": "pertanyaan"}),
        "q16": ringkas_q16,
    }


def ringkas_kelompok(data, kol, q, cfg):
    keys = [kol] if isinstance(kol, str) else list(kol)
    if any(k not in data for k in keys):
        return pd.DataFrame()
    d = data.dropna(subset=keys).copy()
    baris = []
    grouped = d.groupby(keys[0]) if len(keys) == 1 else d.groupby(keys)
    for g, sub in grouped:
        nilai_q = sub[q].stack().dropna()
        jumlah_mhs = sub["id_anonim"].nunique()
        aspek_valid = sub[q].mean().dropna()
        kunci_baris = {keys[0]: g} if len(keys) == 1 else dict(zip(keys, g))
        if keys == ["dosen"] and "mata_kuliah" in sub:
            mk_diajar = sorted(sub["mata_kuliah"].dropna().astype(str).unique().tolist())
            kunci_baris["jumlah_mk_diajar"] = len(mk_diajar)
            kunci_baris["mata_kuliah_diajar"] = ", ".join(mk_diajar)
        r = {
            **kunci_baris, "n_isian": int(len(sub)), "n_mahasiswa": int(jumlah_mhs),
            "rata_rata": sub["skor"].mean(), "median": sub["skor"].median(), "sd": sub["skor"].std(),
            "ci_bawah": np.nan, "ci_atas": np.nan,
            "persen_nilai_5": (nilai_q == 5).mean() * 100 if len(nilai_q) else np.nan,
            "persen_nilai_1_3": (nilai_q <= 3).mean() * 100 if len(nilai_q) else np.nan,
            "persen_isian_seragam": sub["asal_asalan"].mean() * 100,
            "rata_rata_tanpa_seragam": sub.loc[~sub["asal_asalan"], "skor"].mean()
            if (~sub["asal_asalan"]).any() else np.nan,
            "aspek_terendah": label_q(aspek_valid.idxmin(), 40) if not aspek_valid.empty else "Tidak tersedia",
        }
        if len(sub) >= cfg.min_isian and jumlah_mhs >= 2:
            ci, _ = boot_cluster(sub, ["skor"], B=1000, seed=cfg.seed)
            r["ci_bawah"], r["ci_atas"] = ci[0, 0], ci[1, 0]
        baris.append(r)
    kolom_mk = ["jumlah_mk_diajar", "mata_kuliah_diajar"] if keys == ["dosen"] else []
    kolom_hasil = keys + kolom_mk + ["n_isian", "n_mahasiswa", "rata_rata", "median", "sd", "ci_bawah", "ci_atas",
                                     "persen_nilai_5", "persen_nilai_1_3", "persen_isian_seragam",
                                     "rata_rata_tanpa_seragam", "aspek_terendah"]
    t = pd.DataFrame(baris, columns=kolom_hasil)
    if t.empty:
        return t
    t["predikat"] = t["rata_rata"].map(predikat)
    t["status_data"] = np.where(
        t["n_isian"] < cfg.min_isian, f"Indikatif (n<{cfg.min_isian})",
        np.where(t["n_mahasiswa"] < 2, "Indikatif (mahasiswa<2)", "Memadai"))
    t = t.sort_values("rata_rata", ascending=False, na_position="last").reset_index(drop=True)
    rank = t["rata_rata"].rank(ascending=False, method="min")
    t["peringkat"] = [int(v) if pd.notna(v) else None for v in rank]
    if len(keys) > 1 and "mata_kuliah" in keys:
        rank_mk = t.groupby("mata_kuliah")["rata_rata"].rank(ascending=False, method="min")
        t["peringkat_dalam_mk"] = [int(v) if pd.notna(v) else None for v in rank_mk]
    return t
