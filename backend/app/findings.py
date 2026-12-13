"""Komentar, keluhan/saran, tema, rekomendasi, validasi (Sel 11-17 notebook)."""
import textwrap

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score, confusion_matrix

from .config import SKOR_BAIK, SKOR_SANGAT_BAIK
from .stats import pendekkan
from .text_rules import (
    KOSONGAN, TEMA_UMUM, bersihkan, buat_penyensor, klasifikasi_otomatis,
    klasifikasi_segmen, pecah_klausa,
)

TINDAK_LANJUT = {
    "Fasilitas dan lingkungan kelas": "Periksa kondisi ruang kelas, fasilitas pembelajaran, AC, proyektor, dan jaringan.",
    "Jadwal, kehadiran, dan mode kuliah": "Tinjau kesesuaian jadwal, kehadiran, dan pelaksanaan perkuliahan daring maupun tatap muka.",
    "Praktik dan studi kasus": "Tinjau porsi praktik dan studi kasus serta kesesuaiannya dengan capaian pembelajaran.",
    "Tugas dan beban belajar": "Evaluasi distribusi tugas, tenggat waktu, dan kesesuaian beban belajar dengan bobot SKS.",
    "Penilaian dan umpan balik": "Perjelas rubrik penilaian dan evaluasi ketepatan waktu pemberian umpan balik.",
    "Interaksi dan sikap dosen": "Dorong komunikasi dua arah dan sampaikan masukan secara konstruktif melalui program studi.",
    "Materi dan media pembelajaran": "Tinjau relevansi materi, referensi, dan media pembelajaran yang digunakan.",
    "Metode dan penyampaian materi": "Evaluasi metode pembelajaran, kecepatan penyampaian, dan penggunaan contoh atau ilustrasi.",
    "Administrasi dan dukungan": "Identifikasi hambatan administrasi dan koordinasikan perbaikan layanan pendukung.",
    TEMA_UMUM: "Perlu pemeriksaan manual karena objek masukan belum teridentifikasi secara spesifik.",
}
JENIS_TEMUAN = ["Keluhan", "Saran", "Keluhan & Saran"]


def komentar_tables(ctx, cfg):
    """Menambah kolom komentar ke df_a (in-place pada ctx) dan menghitung frekuensi kata."""
    df_a, raw, col, q = ctx["df_a"], ctx["raw"], ctx["col"], ctx["q"]
    sensor = buat_penyensor(raw, col.get("nim"), col.get("nama"), col.get("dosen"))
    if col.get("komentar"):
        df_a["komentar"] = raw.loc[df_a.index, col["komentar"]].fillna("").astype(str).map(sensor)
        df_a.loc[df_a["komentar"] == "nan", "komentar"] = ""
    else:
        df_a["komentar"] = ""
    df_a["komentar_bersih"] = df_a["komentar"].map(bersihkan)
    df_a["komentar_ada"] = df_a["komentar"].str.len() > 0
    df_a["komentar_bermakna"] = (
        df_a["komentar_ada"] & ~df_a["komentar"].str.match(KOSONGAN)
        & (df_a["komentar"].str.split().str.len() >= 2))
    df_a["komentar_salinan"] = df_a["komentar_ada"] & df_a.duplicated(["id_anonim", "komentar"], keep="first")
    df_a["komentar_dipakai"] = df_a["komentar_bermakna"] & ~df_a["komentar_salinan"]

    info = {
        "n_isian": int(len(df_a)), "berkomentar": int(df_a["komentar_ada"].sum()),
        "persen_berkomentar": round(float(df_a["komentar_ada"].mean() * 100), 1) if len(df_a) else None,
        "tidak_informatif": int((df_a["komentar_ada"] & ~df_a["komentar_bermakna"]).sum()),
        "salinan": int(df_a["komentar_salinan"].sum()),
        "dipakai": int(df_a["komentar_dipakai"].sum()),
    }

    kata = pd.DataFrame()
    bersih = df_a.loc[df_a["komentar_dipakai"] & (df_a["komentar_bersih"] != ""), "komentar_bersih"]
    if len(bersih) >= 5:
        cv = CountVectorizer(max_features=1000)
        C = cv.fit_transform(bersih)
        T = TfidfVectorizer(vocabulary=cv.vocabulary_).fit_transform(bersih)
        kata = pd.DataFrame({
            "kata": cv.get_feature_names_out(),
            "frekuensi": np.asarray(C.sum(axis=0)).ravel(),
            "rata_tfidf": np.asarray(T.mean(axis=0)).ravel().round(4)})

    rendah = df_a[df_a["skor"] <= SKOR_BAIK].copy()
    rendah["butir_bernilai_rendah"] = rendah[q].apply(
        lambda r: ", ".join(x for x in q if pd.notna(r[x]) and r[x] <= 2), axis=1)
    daftar_rendah = rendah[["id_anonim", "mata_kuliah", "dosen", "rata_rata", "predikat",
                            "butir_bernilai_rendah", "komentar"]].rename(
        columns={"komentar": "komentar_tersensor"}).sort_values("rata_rata").reset_index(drop=True)
    return info, kata, rendah, daftar_rendah


def temuan_tables(ctx, cfg, rendah):
    df_a = ctx["df_a"]
    n_kom = int(df_a["komentar_dipakai"].sum())
    baris = []
    for idx, r in df_a.loc[df_a["komentar_dipakai"]].iterrows():
        sebelumnya = ""
        for no, sg in enumerate(pecah_klausa(r["komentar"]), 1):
            jenis, tema, tema_semua, aksi_, dari_k = klasifikasi_segmen(sg, konteks=sebelumnya)
            sebelumnya = sg
            baris.append({
                "idx_isian": idx, "id_anonim": r["id_anonim"],
                "mata_kuliah": r.get("mata_kuliah"), "dosen": r.get("dosen"),
                "rata_rata": r["skor"], "predikat": r["predikat"], "no_klausa": no,
                "segmen": sg, "jenis": jenis, "tema": tema,
                "tema_semua": "; ".join(tema_semua), "dapat_ditindaklanjuti": aksi_,
                "tema_dari_konteks": dari_k})
    seg_all = pd.DataFrame(baris, columns=[
        "idx_isian", "id_anonim", "mata_kuliah", "dosen", "rata_rata", "predikat", "no_klausa",
        "segmen", "jenis", "tema", "tema_semua", "dapat_ditindaklanjuti", "tema_dari_konteks"])
    seg = seg_all[seg_all["jenis"].isin(JENIS_TEMUAN + ["Pertahankan"])].copy() if not seg_all.empty else seg_all.copy()
    if not seg.empty:
        seg["adalah_keluhan"] = seg["jenis"].fillna("").astype(str).str.contains("Keluhan")
        seg["adalah_saran"] = seg["jenis"].fillna("").astype(str).str.contains("Saran")
    else:
        seg["adalah_keluhan"] = pd.Series(dtype=bool)
        seg["adalah_saran"] = pd.Series(dtype=bool)

    def level_dasar(r):
        if not r["dapat_ditindaklanjuti"] or r["jenis"] == "Pertahankan":
            return 0
        if r["adalah_keluhan"]:
            return 2 if r["rata_rata"] <= SKOR_BAIK else (1 if r["rata_rata"] <= SKOR_SANGAT_BAIK else 0)
        return 1 if r["rata_rata"] <= SKOR_BAIK else 0

    if len(seg):
        seg["_lvl"] = seg.apply(level_dasar, axis=1)
        kk = seg[seg["adalah_keluhan"] & seg["dapat_ditindaklanjuti"]]
        ulang = (kk.groupby(["mata_kuliah", "tema"])["idx_isian"].nunique()
                 .rename("n_isian_serupa_mk").reset_index() if len(kk) else
                 pd.DataFrame(columns=["mata_kuliah", "tema", "n_isian_serupa_mk"]))
        seg = seg.merge(ulang, on=["mata_kuliah", "tema"], how="left") if len(ulang) else seg
        seg["n_isian_serupa_mk"] = seg.get("n_isian_serupa_mk", 0)
        if not isinstance(seg["n_isian_serupa_mk"], pd.Series):
            seg["n_isian_serupa_mk"] = 0
        seg["n_isian_serupa_mk"] = pd.to_numeric(seg["n_isian_serupa_mk"], errors="coerce").fillna(0).astype(int)
        seg["berulang"] = seg["adalah_keluhan"] & (seg["n_isian_serupa_mk"] >= 3)
        seg["_lvl"] = np.where(seg["berulang"], np.minimum(seg["_lvl"] + 1, 2), seg["_lvl"])
        seg["prioritas"] = seg["_lvl"].map({0: "Rendah", 1: "Sedang", 2: "Tinggi"})
        seg.loc[seg["jenis"] == "Pertahankan", "prioritas"] = "-"
        seg = seg.drop(columns="_lvl")
    else:
        seg["n_isian_serupa_mk"] = pd.Series(dtype=int)
        seg["berulang"] = pd.Series(dtype=bool)
        seg["prioritas"] = pd.Series(dtype=str)
    seg["verifikasi_manual"] = ""

    temuan = seg[seg["jenis"].isin(JENIS_TEMUAN)].copy() if not seg.empty else seg.copy()
    if not temuan.empty:
        temuan["adalah_keluhan"] = temuan["jenis"].fillna("").astype(str).str.contains("Keluhan")
        temuan["adalah_saran"] = temuan["jenis"].fillna("").astype(str).str.contains("Saran")
    aksi = temuan[temuan["dapat_ditindaklanjuti"]].copy() if not temuan.empty else temuan.copy()

    nk = int(temuan.loc[temuan["adalah_keluhan"], "idx_isian"].nunique()) if not temuan.empty else 0
    ns = int(temuan.loc[temuan["adalah_saran"], "idx_isian"].nunique()) if not temuan.empty else 0
    info = {
        "klausa_dianalisis": int(len(seg_all)), "komentar_dianalisis": n_kom,
        "komentar_keluhan": nk, "komentar_saran": ns,
        "persen_keluhan": round(nk / n_kom * 100, 1) if n_kom else None,
        "persen_saran": round(ns / n_kom * 100, 1) if n_kom else None,
        "temuan_spesifik": int(aksi["idx_isian"].nunique()) if not aksi.empty else 0,
        "pertahankan": int(seg.loc[seg["jenis"] == "Pertahankan", "idx_isian"].nunique()) if not seg.empty else 0,
        "prioritas_distribusi": (temuan["prioritas"].value_counts()
                                 .reindex(["Tinggi", "Sedang", "Rendah"], fill_value=0).to_frame("jumlah_klausa")
                                 .reset_index().rename(columns={"index": "prioritas"})) if not temuan.empty
        else pd.DataFrame({"prioritas": ["Tinggi", "Sedang", "Rendah"], "jumlah_klausa": [0, 0, 0]}),
    }

    tak = pd.DataFrame()
    if not rendah.empty and "komentar" in rendah:
        idx_tertangkap = set(temuan["idx_isian"]) if not temuan.empty else set()
        tak = rendah[~rendah.index.isin(idx_tertangkap)
                     & rendah["komentar"].fillna("").ne("")].copy()
        if not tak.empty:
            tak["butir_bernilai_rendah"] = tak[ctx["q"]].apply(
                lambda r: ", ".join(x for x in ctx["q"] if pd.notna(r[x]) and r[x] <= 2), axis=1)
            tak = tak[["id_anonim", "mata_kuliah", "rata_rata", "predikat",
                       "butir_bernilai_rendah", "komentar"]].rename(
                columns={"komentar": "komentar_tersensor"}).sort_values("rata_rata").reset_index(drop=True)
    return info, seg_all, seg, temuan, aksi, tak


def ringkas_tema(temuan, n_kom):
    kolom = ["tema", "jumlah_komentar", "komentar_keluhan", "komentar_saran",
             "prioritas_tinggi", "rata_skor_isian", "persen_dari_komentar"]
    if temuan.empty:
        return pd.DataFrame(columns=kolom)
    r = pd.DataFrame({
        "jumlah_komentar": temuan.groupby("tema")["idx_isian"].nunique(),
        "komentar_keluhan": temuan[temuan["adalah_keluhan"]].groupby("tema")["idx_isian"].nunique(),
        "komentar_saran": temuan[temuan["adalah_saran"]].groupby("tema")["idx_isian"].nunique(),
        "prioritas_tinggi": temuan[temuan["prioritas"] == "Tinggi"].groupby("tema")["idx_isian"].nunique(),
        "rata_skor_isian": temuan.groupby("tema")["rata_rata"].mean(),
    }).fillna(0)
    for c in ["jumlah_komentar", "komentar_keluhan", "komentar_saran", "prioritas_tinggi"]:
        r[c] = r[c].astype(int)
    r["rata_skor_isian"] = r["rata_skor_isian"].round(2)
    r["persen_dari_komentar"] = (r["jumlah_komentar"] / max(n_kom, 1) * 100).round(1)
    return r.sort_values(["jumlah_komentar", "prioritas_tinggi"], ascending=False).reset_index()


def saran_per_kelompok(ctx, temuan, aksi, kol, kode_dosen, cfg):
    df_a = ctx["df_a"]
    d = df_a[df_a[kol].notna()].copy()
    if d.empty:
        return pd.DataFrame()
    dasar = d.groupby(kol).agg(jumlah_isian=("skor", "size"), rata_skor=("skor", "mean"),
                               jumlah_komentar=("komentar_dipakai", "sum"))
    t = temuan[temuan[kol].notna()].copy() if not temuan.empty else temuan.copy()
    if not t.empty:
        dasar["isian_dengan_keluhan"] = t[t["adalah_keluhan"]].groupby(kol)["idx_isian"].nunique()
        dasar["isian_dengan_saran"] = t[t["adalah_saran"]].groupby(kol)["idx_isian"].nunique()
        dasar["temuan_prioritas_tinggi"] = t[t["prioritas"] == "Tinggi"].groupby(kol)["idx_isian"].nunique()
    else:
        dasar["isian_dengan_keluhan"] = dasar["isian_dengan_saran"] = dasar["temuan_prioritas_tinggi"] = 0
    dasar = dasar.fillna(0)
    for c in ["jumlah_komentar", "isian_dengan_keluhan", "isian_dengan_saran", "temuan_prioritas_tinggi"]:
        dasar[c] = dasar[c].astype(int)
    dasar["persen_isian_ada_keluhan"] = (
        dasar["isian_dengan_keluhan"] / dasar["jumlah_isian"].replace(0, np.nan) * 100).fillna(0).round(1)
    if not aksi.empty:
        sub = aksi[aksi[kol].notna() & (aksi["tema"] != TEMA_UMUM)]
        if not sub.empty:
            dasar["tema_dominan"] = sub.groupby(kol)["tema"].agg(lambda s: s.value_counts().index[0])
    dasar["rata_skor"] = dasar["rata_skor"].round(2)
    dasar["status_data"] = np.where(dasar["jumlah_isian"] >= cfg.min_isian, "Memadai", f"Indikatif (n<{cfg.min_isian})")
    hasil = dasar.reset_index().sort_values(
        ["temuan_prioritas_tinggi", "isian_dengan_keluhan"], ascending=False)
    if kol == "dosen":
        hasil["dosen_anonim"] = hasil["dosen"].astype(str).map(kode_dosen).fillna("Dosen-tidak-terpetakan")
        hasil = hasil.drop(columns=["dosen"])
    return hasil.reset_index(drop=True)


def rekomendasi_tema(temuan):
    rek = []
    if temuan.empty:
        return pd.DataFrame(columns=["tema", "jumlah_komentar", "prioritas_tinggi", "mk_terbanyak",
                                     "contoh_kutipan_tersensor", "usulan_awal_tindak_lanjut", "status_validasi_prodi"])
    for tema_, g in temuan.groupby("tema"):
        ga = g.sort_values("rata_rata")
        contoh = [textwrap.shorten(str(s), width=220, placeholder="...") for s in ga["segmen"].head(3)]
        rek.append({
            "tema": tema_, "jumlah_komentar": int(g["idx_isian"].nunique()),
            "prioritas_tinggi": int(g.loc[g["prioritas"] == "Tinggi", "idx_isian"].nunique()),
            "mk_terbanyak": "; ".join(f"{m} ({n})" for m, n in g["mata_kuliah"].value_counts().head(3).items()),
            "contoh_kutipan_tersensor": " || ".join(contoh),
            "usulan_awal_tindak_lanjut": TINDAK_LANJUT.get(tema_, "Perlu pemeriksaan dan validasi manual."),
            "status_validasi_prodi": "Belum diverifikasi"})
    return pd.DataFrame(rek).sort_values(["prioritas_tinggi", "jumlah_komentar"], ascending=False).reset_index(drop=True)


def _kategori_biner(label):
    label = str(label).strip().lower()
    if label in ["keluhan", "saran", "keluhan dan saran", "keluhan & saran"]:
        return "Temuan"
    if label in ["bukan", "tidak terdeteksi"]:
        return "Bukan Temuan"
    return np.nan


def validasi_tables(seg_all, temuan, cfg):
    """Sel 16-17: sampel 30 terdeteksi + 30 tidak, label otomatis, uji kesesuaian (BUKAN validasi manusia)."""
    n_sampel = 30
    sampel_ditandai = temuan.sample(n=min(n_sampel, len(temuan)), random_state=cfg.seed) if not temuan.empty else temuan
    kandidat = seg_all.copy()
    if "jenis" in kandidat:
        kandidat = kandidat[kandidat["jenis"].isna()]
    if "segmen" in kandidat:
        kandidat = kandidat[kandidat["segmen"].fillna("").astype(str).str.split().str.len().ge(4)]
    sampel_tidak = kandidat.sample(n=min(n_sampel, len(kandidat)), random_state=cfg.seed) if not kandidat.empty else kandidat

    def siapkan(data, kelompok):
        if data.empty:
            return pd.DataFrame(columns=["idx_isian", "mata_kuliah", "rata_rata", "tema", "segmen",
                                         "label_otomatis", "label_manual", "catatan_validator"])
        h = pd.DataFrame(index=data.index)
        h["idx_isian"] = data.get("idx_isian", data.index)
        h["mata_kuliah"] = data.get("mata_kuliah", "Tidak tersedia")
        h["rata_rata"] = data.get("rata_rata", np.nan)
        h["tema"] = data.get("tema", "Belum terklasifikasi")
        h["segmen"] = data.get("segmen", "")
        h["label_otomatis"] = data["jenis"].fillna("Tidak terdeteksi") if "jenis" in data else kelompok
        h["label_manual"] = ""
        h["catatan_validator"] = ""
        return h

    sampel = pd.concat([siapkan(sampel_ditandai, "Terdeteksi"), siapkan(sampel_tidak, "Tidak terdeteksi")],
                       ignore_index=True)
    if not sampel.empty:
        sampel = sampel.sample(frac=1, random_state=cfg.seed).reset_index(drop=True)
        sampel.insert(0, "nomor_validasi", np.arange(1, len(sampel) + 1))
    terisi = sampel.copy()
    if not terisi.empty:
        terisi["label_manual"] = terisi["segmen"].apply(klasifikasi_otomatis)
        terisi["catatan_validator"] = ("Klasifikasi otomatis berbasis pola kata kunci; belum diverifikasi manusia")

    info = {"n_sampel": int(len(terisi)), "n_terdeteksi": int(len(sampel_ditandai)),
            "n_tidak": int(len(sampel_tidak)), "metrik": [], "confusion": None,
            "sesuai": 0, "tidak_sesuai": 0}
    hasil_uji = pd.DataFrame()
    detail = pd.DataFrame()
    if not terisi.empty:
        d = terisi.copy()
        d["kategori_otomatis"] = d["label_otomatis"].apply(_kategori_biner)
        d["kategori_pembanding"] = d["label_manual"].apply(_kategori_biner)
        valid = d.dropna(subset=["kategori_otomatis", "kategori_pembanding"]).copy()
        if len(valid) > 0:
            labels = ["Bukan Temuan", "Temuan"]
            cm = confusion_matrix(valid["kategori_pembanding"], valid["kategori_otomatis"], labels=labels)
            tn, fp, fn, tp = cm.ravel()
            hasil_uji = pd.DataFrame({
                "Metrik": ["Accuracy", "Precision", "Recall", "F1-score", "Specificity"],
                "Nilai": [accuracy_score(valid["kategori_pembanding"], valid["kategori_otomatis"]),
                          precision_score(valid["kategori_pembanding"], valid["kategori_otomatis"],
                                          pos_label="Temuan", zero_division=0),
                          recall_score(valid["kategori_pembanding"], valid["kategori_otomatis"],
                                       pos_label="Temuan", zero_division=0),
                          f1_score(valid["kategori_pembanding"], valid["kategori_otomatis"],
                                   pos_label="Temuan", zero_division=0),
                          tn / (tn + fp) if (tn + fp) else np.nan]})
            valid["sesuai"] = valid["kategori_otomatis"] == valid["kategori_pembanding"]
            info.update(metrik=hasil_uji.to_dict("records"), confusion=cm.tolist(),
                        sesuai=int(valid["sesuai"].sum()), tidak_sesuai=int((~valid["sesuai"]).sum()))
            detail = valid
    info["catatan"] = ("Angka di sini hanya menunjukkan seberapa sering dua aturan otomatis saling sepakat. "
                       "Itu bukan penilaian manusia dan tidak boleh disebut sebagai akurasi terhadap penilaian manusia.")
    return info, sampel, terisi, hasil_uji, detail
