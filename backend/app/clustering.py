"""Clustering topik komentar (Sel 18-20) — OPSIONAL & lazy.

Butuh sentence-transformers + torch (model MPNet ~1 GB). Tidak diimpor saat
startup dan tidak masuk requirements utama. Bila tidak terpasang, API
mengembalikan status 'failed' dengan alasan, bukan error 500.
"""
import re

from .text_rules import STOP, bersihkan


def siapkan_mask(df, kunci_dosen_fn):
    mask_set = set()
    if "mata_kuliah" in df:
        for m in df["mata_kuliah"].dropna().unique():
            m = str(m).strip().lower()
            if len(m) >= 3:
                mask_set.add(m)
    if "dosen" in df:
        for dsn in df["dosen"].dropna().unique():
            for w in kunci_dosen_fn(dsn).split():
                if len(w) >= 5:
                    mask_set.add(w)
    return sorted(mask_set, key=len, reverse=True)


def siapkan_teks_model(teks, mask):
    t = re.sub(r"\[(nim|nama|dosen)\]", " ", str(teks).lower())
    if mask:
        pola = r"\b(?:" + "|".join(map(re.escape, mask)) + r")\b"
        t = re.compile(pola, flags=re.I).sub(" ", t)
    return " ".join(t.split())


def run_clustering(komentar, skor, mask, cfg):
    """komentar: teks tersensor untuk df_kom. Mengembalikan dict status+hasil."""
    base = {"status": "skipped", "alasan": "", "model_embedding": None, "k": cfg.k_topik,
            "n_komentar": len(komentar), "silhouette_cosine": None, "ari_rata_rata": None,
            "profil": [], "representatif": {}, "sensitivitas_k": [], "stabilitas_seed": []}
    teks_model = [siapkan_teks_model(t, mask) for t in komentar]
    keep = [i for i, t in enumerate(teks_model) if len(t.split()) >= 2]
    if len(keep) < 20:
        base["alasan"] = f"Komentar untuk clustering terlalu sedikit ({len(keep)} < 20). Analisis dilewati."
        return base
    if not (2 <= cfg.k_topik < len(keep)):
        base.update(status="failed", alasan="k_topik harus >= 2 dan < jumlah komentar.")
        return base
    try:
        import numpy as np
        import pandas as pd
        from sentence_transformers import SentenceTransformer
        from sklearn.cluster import KMeans
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics import adjusted_rand_score, silhouette_score
        from sklearn.metrics.pairwise import cosine_similarity
        from sklearn.preprocessing import normalize
    except ImportError as e:
        base.update(status="failed",
                    alasan=f"sentence-transformers belum terpasang ({e}). Pasang requirements-optional.txt untuk mengaktifkan clustering.")
        return base

    from .config import MODEL_EMBEDDING, NAMA_TOPIK_MANUAL, SEEDS_UJI

    teks = [teks_model[i] for i in keep]
    kom = [str(komentar[i]) for i in keep]
    sk = [skor[i] for i in keep]
    emb = normalize(SentenceTransformer(MODEL_EMBEDDING).encode(
        teks, batch_size=32, show_progress_bar=False, convert_to_numpy=True), norm="l2")
    n_unik = np.unique(emb, axis=0).shape[0]
    if n_unik < cfg.k_topik:
        base.update(status="failed", alasan="Embedding unik lebih sedikit daripada k_topik.")
        return base

    km = KMeans(n_clusters=cfg.k_topik, random_state=cfg.seed, n_init=20, max_iter=500)
    label = km.fit_predict(emb)
    sil = float(silhouette_score(emb, label, metric="cosine")) if 2 <= len(set(label)) < len(label) else None

    sens = []
    for kk in range(2, 9):
        if kk > n_unik:
            sens.append({"K": kk, "silhouette_cosine": None, "cluster_terkecil": None,
                         "cluster_terbesar": None, "status": "Dilewati", "dipakai": "ya" if kk == cfg.k_topik else ""})
            continue
        lab = KMeans(n_clusters=kk, random_state=cfg.seed, n_init=20, max_iter=500).fit_predict(emb)
        vc = pd.Series(lab).value_counts()
        s = float(silhouette_score(emb, lab, metric="cosine")) if 2 <= len(vc) < len(emb) else None
        sens.append({"K": kk, "silhouette_cosine": round(s, 4) if s is not None else None,
                     "cluster_terkecil": int(vc.min()), "cluster_terbesar": int(vc.max()),
                     "status": "Berhasil", "dipakai": "ya" if kk == cfg.k_topik else ""})

    stab = []
    for sd in SEEDS_UJI:
        lab = KMeans(n_clusters=cfg.k_topik, random_state=sd, n_init=20, max_iter=500).fit_predict(emb)
        s = float(silhouette_score(emb, lab, metric="cosine")) if 2 <= len(set(lab)) < len(lab) else None
        stab.append({"seed_uji": sd, "ARI_terhadap_model_final": round(float(adjusted_rand_score(label, lab)), 4),
                     "silhouette_cosine": round(s, 4) if s is not None else None})
    ari = float(np.mean([r["ARI_terhadap_model_final"] for r in stab])) if stab else None

    nama_topik = {c: NAMA_TOPIK_MANUAL.get(c, f"Topik {c}") for c in range(cfg.k_topik)}
    stop_topik = set(STOP).union({
        "materi", "baik", "jelas", "mudah", "paham", "pembelajaran", "ajar", "proses",
        "memberikan", "membantu", "disampaikan", "diberikan", "berjalan", "mengerti"})
    bersih2 = [bersihkan(t) for t in kom]
    docs = pd.Series(bersih2).groupby(label).apply(lambda x: " ".join(x))
    kata_kunci = {}
    try:
        tv = TfidfVectorizer(stop_words=list(stop_topik), ngram_range=(1, 2), sublinear_tf=True, max_features=3000)
        M = tv.fit_transform(docs)
        fitur = tv.get_feature_names_out()
        for pos, c in enumerate(docs.index):
            bobot = M[pos].toarray().ravel()
            kata_kunci[int(c)] = [fitur[i] for i in bobot.argsort()[::-1] if bobot[i] > 0][:8]
    except ValueError:
        pass

    profil, repr_ = [], {}
    for c in range(cfg.k_topik):
        idx = np.where(label == c)[0]
        sub_skor = [sk[i] for i in idx]
        profil.append({
            "cluster": int(c), "nama_topik": nama_topik[c], "jumlah_komentar": int(len(idx)),
            "persen": round(len(idx) / len(kom) * 100, 1) if kom else None,
            "rata_skor_isian": round(float(np.nanmean(sub_skor)), 2) if sub_skor else None,
            "persen_skor_di_bawah_sangat_baik": round(float(np.mean([s <= 4.20 for s in sub_skor]) * 100), 1) if sub_skor else None,
            "kata_kunci": ", ".join(kata_kunci.get(c, [])),
        })
        if len(idx):
            sim = cosine_similarity(emb[idx], km.cluster_centers_[c].reshape(1, -1)).ravel()
            repr_[str(c)] = [kom[idx[j]][:300] for j in np.argsort(sim)[::-1][:3]]

    base.update(status="ok", alasan="", model_embedding=MODEL_EMBEDDING,
                silhouette_cosine=round(sil, 4) if sil is not None else None,
                ari_rata_rata=round(ari, 4) if ari is not None else None,
                profil=profil, representatif=repr_, sensitivitas_k=sens, stabilitas_seed=stab,
                labels=[int(x) for x in label], keep_positions=keep)
    return base
