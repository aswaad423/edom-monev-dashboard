"""Muat hasil topik komentar dari CSV ekspor notebook (Cara 1 — ringan).

Dashboard tidak menghitung ulang MPNet + K-Means di server: empat CSV hasil
notebook di folder `data/` dibaca langsung, lalu disajikan lewat payload API
dan tabel ekspor. Bila library clustering opsional dipasang dan diminta,
`clustering.py` tetap bisa menghitung ulang dan hasil hitungnya yang dipakai.
"""
import math
import os
from pathlib import Path

import pandas as pd

NAMA_FILE = {
    "profil": "topik_profil.csv",
    "sensitivitas": "topik_sensitivitas_k.csv",
    "stabilitas": "topik_stabilitas_seed.csv",
    "evaluasi": "evaluasi_model.csv",
    "representatif": "topik_komentar_representatif.csv",
}
_BATAS_SILHOUETTE_KASAR = 0.25
_CATATAN_KASAR = (
    "CATATAN: Silhouette di bawah 0,25. Pemisahan cluster relatif lemah dan "
    "hasil perlu ditafsirkan sebagai pengelompokan kasar."
)


def _folder_data():
    kandidat = []
    env = os.environ.get("TOPIK_DATA_DIR", "").strip()
    if env:
        kandidat.append(Path(env))
    sini = Path(__file__).resolve()
    # lokal: D:/deploy_ds/backend/app/topik_csv.py -> D:/deploy_ds/data
    # docker: /app/app/topik_csv.py -> /app/data
    kandidat.extend([sini.parents[2] / "data", sini.parents[1] / "data"])
    for p in kandidat:
        if p.is_dir() and (p / NAMA_FILE["profil"]).is_file():
            return p
    return None


def _baca_csv(path):
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = [str(c).strip() for c in df.columns]
    # Buang kolom ekstra ala Excel (Unnamed/kolom kosong) agar tidak muncul peringatan.
    buang = [c for c in df.columns if not c or c.lower().startswith("unnamed")]
    if buang:
        df = df.drop(columns=buang)
    df = df.dropna(how="all")
    df.columns = [c.strip() for c in df.columns]
    return df


def _native(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, bool):
        return v
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def _records(df, int_cols=(), float_cols=()):
    df = df.copy()
    for c in int_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in float_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    out = []
    for row in df.to_dict("records"):
        rec = {}
        for k, v in row.items():
            v = _native(v)
            if k in int_cols and v is not None:
                v = int(round(float(v)))
            elif k in float_cols and v is not None:
                v = float(v)
            elif isinstance(v, str):
                v = v.strip()
            rec[str(k).strip()] = v
        out.append(rec)
    return out


def _kosong(status, alasan):
    return {
        "status": status,
        "sumber": "csv_notebook",
        "alasan": alasan,
        "model_embedding": None,
        "algoritma": None,
        "seed": None,
        "k": None,
        "n_komentar": 0,
        "silhouette_cosine": None,
        "ari_rata_rata": None,
        "profil": [],
        "representatif": {},
        "representatif_rows": [],
        "sensitivitas_k": [],
        "stabilitas_seed": [],
        "evaluasi_model": None,
        "catatan_silhouette": None,
    }


def load_topik_csv():
    """Kembalikan payload `topik` dari CSV notebook, atau status failed bila tidak lengkap."""
    folder = _folder_data()
    if folder is None:
        return _kosong(
            "failed",
            "Folder data/ berisi CSV hasil topik belum ditemukan. Letakkan "
            "topik_profil.csv, topik_sensitivitas_k.csv, topik_stabilitas_seed.csv, "
            "dan evaluasi_model.csv di folder data/ (atau atur env TOPIK_DATA_DIR).",
        )
    wajib = [NAMA_FILE[k] for k in ("profil", "sensitivitas", "stabilitas", "evaluasi")]
    hilang = [nama for nama in wajib if not (folder / nama).is_file()]
    if hilang:
        return _kosong("failed", "Berkas CSV topik belum lengkap: " + ", ".join(hilang))
    try:
        profil = _records(
            _baca_csv(folder / NAMA_FILE["profil"]),
            int_cols=["cluster", "jumlah_komentar"],
            float_cols=["persen", "rata_skor_isian", "persen_skor_di_bawah_sangat_baik"],
        )
        sensitivitas = _records(
            _baca_csv(folder / NAMA_FILE["sensitivitas"]),
            int_cols=["K", "cluster_terkecil", "cluster_terbesar"],
            float_cols=["silhouette_cosine"],
        )
        stabilitas = _records(
            _baca_csv(folder / NAMA_FILE["stabilitas"]),
            int_cols=["seed_uji"],
            float_cols=["ARI_terhadap_model_final", "silhouette_cosine"],
        )
        evaluasi_rows = _records(
            _baca_csv(folder / NAMA_FILE["evaluasi"]),
            int_cols=["k", "seed", "jumlah_komentar"],
            float_cols=["silhouette_cosine", "ari_rata_rata_antar_seed"],
        )
        representatif_rows = []
        path_rep = folder / NAMA_FILE["representatif"]
        if path_rep.is_file():
            representatif_rows = _records(
                _baca_csv(path_rep),
                int_cols=["cluster", "peringkat"],
            )
    except Exception as e:  # CSV rusak tidak boleh menjatuhkan analisis inti
        return _kosong("failed", f"CSV hasil topik tidak dapat dibaca: {e}")

    if not profil:
        return _kosong("failed", "topik_profil.csv kosong.")
    evaluasi = evaluasi_rows[0] if evaluasi_rows else {}
    profil.sort(key=lambda r: (r.get("cluster") is None, r.get("cluster") or 0))
    sensitivitas.sort(key=lambda r: (r.get("K") is None, r.get("K") or 0))
    representatif_rows.sort(key=lambda r: (
        r.get("cluster") is None, r.get("cluster") or 0,
        r.get("peringkat") is None, r.get("peringkat") or 0,
    ))
    representatif = {}
    for row in representatif_rows:
        c = row.get("cluster")
        teks = row.get("komentar")
        if c is None or teks is None or str(teks).strip() == "":
            continue
        representatif.setdefault(str(int(c)), []).append(str(teks).strip())

    k = evaluasi.get("k")
    if k is None:
        k = len(profil)
    seed = evaluasi.get("seed")
    n_komentar = evaluasi.get("jumlah_komentar")
    if n_komentar is None:
        n_komentar = sum(r.get("jumlah_komentar") or 0 for r in profil)
    silhouette = evaluasi.get("silhouette_cosine")
    if silhouette is None and sensitivitas:
        dipakai = next((r for r in sensitivitas if str(r.get("dipakai", "")).strip().lower() in ("ya", "y", "true", "1")), None)
        silhouette = dipakai.get("silhouette_cosine") if dipakai else None
    ari = evaluasi.get("ari_rata_rata_antar_seed")
    if ari is None and stabilitas:
        nilai = [r.get("ARI_terhadap_model_final") for r in stabilitas if r.get("ARI_terhadap_model_final") is not None]
        ari = sum(nilai) / len(nilai) if nilai else None
    if ari is not None:
        ari = round(float(ari), 4)
    if silhouette is not None:
        silhouette = round(float(silhouette), 4)

    evaluasi_lengkap = {
        **evaluasi,
        "model_embedding": evaluasi.get("model_embedding"),
        "algoritma": evaluasi.get("algoritma", "KMeans"),
        "k": int(k) if k is not None else None,
        "seed": int(seed) if seed is not None else None,
        "jumlah_komentar": int(n_komentar) if n_komentar is not None else None,
        "silhouette_cosine": silhouette,
        "ari_rata_rata_antar_seed": ari,
    }

    return {
        "status": "ok",
        "sumber": "csv_notebook",
        "alasan": "",
        "model_embedding": evaluasi.get("model_embedding"),
        "algoritma": evaluasi.get("algoritma", "KMeans"),
        "seed": evaluasi_lengkap["seed"],
        "k": evaluasi_lengkap["k"],
        "n_komentar": evaluasi_lengkap["jumlah_komentar"],
        "silhouette_cosine": silhouette,
        "ari_rata_rata": ari,
        "profil": profil,
        "representatif": representatif,
        "representatif_rows": representatif_rows,
        "sensitivitas_k": sensitivitas,
        "stabilitas_seed": stabilitas,
        "evaluasi_model": evaluasi_lengkap,
        "catatan_silhouette": (
            _CATATAN_KASAR
            if silhouette is not None and silhouette < _BATAS_SILHOUETTE_KASAR
            else None
        ),
    }
