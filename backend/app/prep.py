"""Baca dataset + penyeragaman nama + skor (Sel 3-6 notebook, tanpa Colab/Drive/display)."""
import difflib
import io
import re

import numpy as np
import pandas as pd

from .config import KATA_MK, KOREKSI_DOSEN_FINAL, KOREKSI_MK_FINAL, N_BUTIR, SINONIM_MK, SKOR_BAIK


class AnalysisError(ValueError):
    pass


def load_dataframe(data: bytes, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    try:
        if name.endswith(".csv"):
            try:
                raw = pd.read_csv(io.BytesIO(data), dtype=str, encoding="utf-8-sig")
            except UnicodeDecodeError:
                raw = pd.read_csv(io.BytesIO(data), dtype=str, encoding="latin-1")
        elif name.endswith((".xlsx", ".xls")):
            raw = pd.read_excel(io.BytesIO(data), dtype=str)
        else:
            raise AnalysisError("Format file harus .csv, .xlsx, atau .xls.")
    except AnalysisError:
        raise
    except Exception as e:
        raise AnalysisError(f"File tidak dapat dibaca: {e}") from e
    raw.columns = raw.columns.astype(str).str.strip()
    raw = raw.rename(columns={c: c.upper() for c in raw.columns if re.fullmatch(r"Q\d+", c, re.I)})
    if raw.empty:
        raise AnalysisError("Dataset kosong.")
    return raw


POLA_KOLOM_SEMESTER = r"semester|tahun\s*akademik|tahun\s*ajaran|periode"


def normalisasi_semester(nilai) -> str:
    """'2025-2' / '2025/2' -> '20252'; nilai lain dibiarkan apa adanya."""
    s = str(nilai or "").strip()
    if not s:
        return ""
    m = re.fullmatch(r"(\d{4})\s*[-/.\s]\s*([12])", s)
    return f"{m.group(1)}{m.group(2)}" if m else s


def label_semester_berkas(frame: pd.DataFrame, label) -> pd.DataFrame:
    """Isi kolom Semester dari input pengguna bila kolom belum ada / masih kosong."""
    label = normalisasi_semester(label)
    if not label:
        return frame
    c = kolom_semester(frame)
    if not c:
        frame["Semester"] = label
        return frame
    kosong = frame[c].fillna("").astype(str).str.strip().str.lower().isin(["", "nan", "none", "null"])
    frame.loc[kosong, c] = label
    return frame


def kolom_semester(raw: pd.DataFrame):
    """Nama kolom semester/tahun ajaran/periode bila ada."""
    return next((c for c in raw.columns if re.search(POLA_KOLOM_SEMESTER, str(c), re.I)), None)


def daftar_semester(raw: pd.DataFrame) -> list:
    """Daftar nilai semester unik (mis. 20261, 20252), terbaru lebih dulu."""
    c = kolom_semester(raw)
    if not c:
        return []
    vals = raw[c].dropna().astype(str).str.strip()
    vals = vals[~vals.str.lower().isin(["", "nan", "none", "null"])]
    return sorted(vals.unique().tolist(), reverse=True)


def filter_semester(raw: pd.DataFrame, semester: str) -> pd.DataFrame:
    """Ambil baris yang semester/tahun ajarannya sama dengan pilihan pengguna."""
    c = kolom_semester(raw)
    if not c:
        return raw.iloc[0:0].copy()
    s = raw[c].fillna("").astype(str).str.strip()
    return raw[s == str(semester).strip()].copy()


def predikat(x):
    if pd.isna(x):
        return np.nan
    if x > 4.20:
        return "Sangat Baik"
    if x > 3.40:
        return "Baik"
    if x > 2.60:
        return "Cukup Baik"
    if x > 1.80:
        return "Kurang Baik"
    return "Tidak Baik"


URUTAN_PREDIKAT = ["Sangat Baik", "Baik", "Cukup Baik", "Kurang Baik", "Tidak Baik"]


def normalisasi_kunci_teks(x):
    x = str(x).strip().lower()
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    return " ".join(x.split())


def kunci_mk(x):
    x = re.sub(r"\(.*?\)", " ", str(x).lower())
    x = " ".join(KATA_MK.get(w, w) for w in x.split() if w != "kelas")
    return SINONIM_MK.get(x, x)


def kunci_dosen(x):
    x = str(x).strip().lower()
    x = re.sub(r"^((pak|bu|ibu|bapak|prof|dr|ir)\b\.?\s*)+", "", x)
    x = x.split(",")[0]
    x = re.split(r"[\s.]+(?:s\.?\s?(?:t|si|kom|pd|ag)|m\.?\s?(?:t|kom|eng|sc|cs|si|pd|hum|e))\b", x)[0]
    x = re.sub(r"\bl\.?\s?m\b\.?", "lm", x)
    x = re.sub(r"\bmuh\b\.?", "muhammad", x)
    return " ".join(re.sub(r"[^a-z ]", " ", x).split())


def pasangan_mirip(nama, cutoff=0.7):
    daftar = sorted(set(pd.Series(nama).dropna()))
    hasil = []
    for i, a in enumerate(daftar):
        for b in daftar[i + 1:]:
            rasio = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
            if rasio >= cutoff:
                hasil.append((a, b, round(rasio, 2)))
    return pd.DataFrame(hasil, columns=["nama_a", "nama_b", "kemiripan"])


PETA_DOSEN_NORMAL = {normalisasi_kunci_teks(k): v for k, v in KOREKSI_DOSEN_FINAL.items()}


def prepare(raw_in: pd.DataFrame, cfg):
    """Mengembalikan dict konteks: raw, df, df_a, kolom terdeteksi, peta, info kualitas awal."""
    raw = raw_in.copy()
    # Kolom 'unnamed' yang sama sekali kosong dibuang; yang berisi dicatat (Sel 3).
    unnamed = [c for c in raw.columns if c.lower().startswith("unnamed")]
    kosong_sama = [c for c in unnamed if raw[c].isna().all()]
    warnings_unnamed = [
        f"Kolom '{c}' berisi {int(raw[c].notna().sum())} nilai -> {raw[c].dropna().tolist()[:3]}"
        for c in unnamed if c not in kosong_sama
    ]
    raw = raw.drop(columns=kosong_sama)

    def kolom(pola):
        return next((c for c in raw.columns if re.search(pola, str(c), re.I)), None)

    col = {
        "nim": kolom(r"^\s*nim\s*$"),
        "nama": kolom(r"^\s*nama(\s+mahasiswa)?\s*$"),
        "mk": kolom(r"^\s*(mk|mata\s*kuliah)\s*$"),
        "dosen": kolom(r"^\s*dosen\s*$"),
        "komentar": kolom(r"komentar|saran|kritik|umpan\s*balik"),
        "rata_rata": kolom(r"rata[\s_-]*rata"),
        "predikat": kolom(r"^\s*predikat\s*$"),
        "semester": kolom(POLA_KOLOM_SEMESTER),
        "no": kolom(r"^\s*no\s*$"),
    }
    if not col["mk"]:
        raise AnalysisError(
            "Kolom mata kuliah (MK) tidak ditemukan. Kolom yang ada: " + ", ".join(map(str, raw.columns)))
    q_all = sorted([c for c in raw.columns if re.fullmatch(r"Q\d+", c)], key=lambda c: int(c[1:]))
    q = [c for c in q_all if int(c[1:]) <= N_BUTIR]
    q_umum = next((c for c in q_all if int(c[1:]) > N_BUTIR), None)
    if not q:
        raise AnalysisError(
            "Kolom Q1, Q2, ... tidak ditemukan. Kolom yang ada: " + ", ".join(map(str, raw.columns)))

    nilai_kasar = raw[q_all].apply(pd.to_numeric, errors="coerce")
    nilai = nilai_kasar.where(nilai_kasar.isin([1, 2, 3, 4, 5]))
    tidak_valid = int((raw[q_all].notna() & nilai.isna()).sum().sum())

    # --- kualitas data awal (Sel 4) ---
    kosong = raw.isna().sum()
    spasi = {}
    for label, c in [("NIM", col["nim"]), ("MK", col["mk"]), ("Dosen", col["dosen"]), ("Komentar", col["komentar"])]:
        if c:
            s = raw[c].dropna().astype(str)
            spasi[label] = int((s != s.str.strip()).sum())
    nim_multi = 0
    if col["nim"] and col["nama"]:
        t = raw[[col["nim"], col["nama"]]].dropna()
        if not t.empty:
            n_nama = t.assign(
                _n=t[col["nim"]].str.replace(r"\s+", "", regex=True).str.upper(),
                _m=t[col["nama"]].str.lower().str.split().str.join(" "),
            ).groupby("_n")["_m"].nunique()
            nim_multi = int((n_nama > 1).sum())
    no_col = col["no"]
    duplikat_penuh = int(raw.drop(columns=[no_col] if no_col else []).duplicated().sum())
    kolom_kosong = [{"kolom": c, "jumlah_kosong": int(v)} for c, v in kosong.items() if v > 0]

    # --- dataframe utama (Sel 5) ---
    df = pd.DataFrame(index=raw.index)
    if col["nim"]:
        nim = raw[col["nim"]].astype("string").str.replace(r"\s+", "", regex=True).str.upper()
        nim = nim.mask(nim.fillna("") == "")
        kode, _ = pd.factorize(nim)
        df["id_anonim"] = [f"R{k + 1:03d}" if k != -1 else f"R_NA_{i + 1:03d}" for i, k in enumerate(kode)]
    else:
        df["id_anonim"] = [f"R_NA_{i + 1:03d}" for i in range(len(raw))]

    mk_asli = raw[col["mk"]].fillna("").astype(str).str.strip()
    mk = mk_asli.map(kunci_mk).str.title().str.replace(" Dan ", " dan ", regex=False)
    mk = mk.replace(KOREKSI_MK_FINAL).replace({"": np.nan, "Nan": np.nan})
    df["mata_kuliah"] = mk

    dosen_invalid = 0
    if col["dosen"]:
        dosen_asli = raw[col["dosen"]].fillna("").astype(str).str.strip()
        dosen_koreksi = dosen_asli.map(lambda x: PETA_DOSEN_NORMAL.get(normalisasi_kunci_teks(x), x))
        kunci = dosen_koreksi.map(kunci_dosen)
        label = dosen_koreksi.groupby(kunci).agg(lambda s: s.value_counts().index[0])
        df["dosen"] = kunci.map(label)
        df.loc[dosen_asli.eq("") | kunci.isin(["", "dosen"]), "dosen"] = np.nan
        dosen_invalid = int(df["dosen"].isna().sum())

    if col["semester"]:
        df["semester"] = raw[col["semester"]].fillna("").astype(str).str.strip().replace("", np.nan)
    df[q_all] = nilai
    df["kelas"] = np.where(
        df["mata_kuliah"].notna() & df.get("dosen", pd.Series([None] * len(df))).notna(),
        df["mata_kuliah"].astype(str) + " | " + df["dosen"].astype(str), None)

    daftar_peta = []
    for kolom_asli, kolom_hasil in [(col["mk"], "mata_kuliah"), (col["dosen"], "dosen")]:
        if kolom_asli and kolom_hasil in df.columns:
            daftar_peta.append(pd.DataFrame({
                "jenis": kolom_hasil, "penulisan_asli": raw[kolom_asli],
                "hasil_seragam": df[kolom_hasil]}).drop_duplicates())
    peta = (pd.concat(daftar_peta, ignore_index=True)
            .sort_values(["jenis", "hasil_seragam"], na_position="last")
            if daftar_peta else pd.DataFrame(columns=["jenis", "penulisan_asli", "hasil_seragam"]))

    # --- skor & penanda kualitas (Sel 6) ---
    df["jumlah_jawaban"] = df[q].count(axis=1)
    df["persentase_jawaban"] = (df["jumlah_jawaban"] / len(q) * 100).round(2)
    df["skor"] = df[q].mean(axis=1)
    df["rata_rata"] = df["skor"].round(2)
    df["predikat"] = df["rata_rata"].map(predikat)
    df["status_kelengkapan"] = np.where(
        df["persentase_jawaban"] >= cfg.batas_kelengkapan, "Lengkap", "Tidak Lengkap")

    beda_rata = beda_pred = None
    if col["rata_rata"]:
        rata_asli = pd.to_numeric(raw[col["rata_rata"]].astype(str).str.replace(",", ".", regex=False), errors="coerce")
        beda_rata = int(((rata_asli - df["rata_rata"]).abs() > 0.011).sum())
    if col["predikat"]:
        pa = raw[col["predikat"]].fillna("").astype(str).str.strip().str.lower()
        beda_pred = int(pa.ne(df["predikat"].fillna("").str.lower()).sum())

    kunci_ganda = [c for c in ["id_anonim", "mata_kuliah", "dosen", "semester"] if c in df.columns]
    df["isian_ganda"] = df.duplicated(kunci_ganda, keep=False) & df["mata_kuliah"].notna()
    df["ganda_lama"] = df.duplicated(kunci_ganda, keep="last") & df["mata_kuliah"].notna()
    df["asal_asalan"] = df[q].nunique(axis=1).eq(1)
    df["semua_lima"] = df[q].eq(5).all(axis=1)

    df_a = (df[~df["ganda_lama"]] if cfg.hapus_isian_ganda else df).copy()
    if df_a.empty:
        raise AnalysisError("Tidak ada isian tersisa setelah penanganan isian ganda.")

    def rata_semua(d):
        return float(d[q].stack().mean()) if len(d) else np.nan

    sens_data = pd.DataFrame({
        "skenario": ["Semua isian (data mentah)", "Analisis utama (isian ganda ditangani)", "Tanpa isian asal-asalan"],
        "n_isian": [len(df), len(df_a), int((~df_a["asal_asalan"]).sum())],
        "rata_rata_skor": [rata_semua(df), rata_semua(df_a), rata_semua(df_a[~df_a["asal_asalan"]])],
    }).round({"rata_rata_skor": 3})

    return {
        "raw": raw, "df": df, "df_a": df_a, "col": col, "q": q, "q_all": q_all, "q_umum": q_umum,
        "peta": peta, "sens_data": sens_data,
        "kualitas_awal": {
            "columns": [{"kolom": c, "terisi": int(raw[c].notna().sum()), "kosong": int(raw[c].isna().sum())}
                        for c in raw.columns],
            "nilai_tidak_valid": tidak_valid,
            "nilai_kosong_total": int(nilai.isna().sum().sum()),
            "kolom_dengan_kosong": kolom_kosong,
            "duplikat_penuh": duplikat_penuh,
            "spasi_berlebih": spasi,
            "nim_multi_nama": nim_multi,
            "warnings_unnamed": warnings_unnamed,
            "beda_rata_rata_asli": beda_rata,
            "beda_predikat_asli": beda_pred,
            "dosen_tidak_valid": dosen_invalid,
            "skor_baik_batas": SKOR_BAIK,
        },
    }
