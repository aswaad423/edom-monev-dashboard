"""Ekspor Excel/CSV seperti Sel 21 notebook (sheet pribadi, beri nama jelas)."""
import io

import pandas as pd


def _tulis_sheet(xw, nama, tabel):
    tabel = tabel.copy()
    for c in tabel.columns:
        if pd.api.types.is_float_dtype(tabel[c]):
            tabel[c] = tabel[c].round(3)
    nama_sheet = str(nama)[:31]
    tabel.to_excel(xw, sheet_name=nama_sheet, index=False)
    ws = xw.sheets[nama_sheet]
    for i, c in enumerate(tabel.columns, 1):
        if len(tabel):
            panjang = int(tabel[c].astype(str).str.len().quantile(0.9))
        else:
            panjang = 10
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(
            60, max(10, panjang + 2, len(str(c)) + 2))
    ws.freeze_panes = "A2"


URUTAN_SHEET = [
    ("Per aspek", "hasil_per_aspek"), ("Per dimensi", "hasil_per_dimensi"),
    ("Per mata kuliah", "hasil_per_mata_kuliah"), ("Per dosen", "hasil_per_dosen"),
    ("Per MK-dosen", "hasil_per_mk_dosen"), ("Per kelas", "hasil_per_kelas"),
    ("Per semester", "hasil_per_semester"), ("Skor rendah", "isian_skor_rendah"),
    ("Rekomendasi", "rekomendasi_tindak_lanjut"), ("Tema saran-keluhan", "saran_keluhan_tema"),
    ("Temuan kutipan", "saran_keluhan_temuan"), ("Profil topik", "topik_profil"),
    ("Sensitivitas K", "topik_sensitivitas_k"), ("Stabilitas seed", "topik_stabilitas_seed"),
    ("Evaluasi model", "evaluasi_model"), ("Sampel validasi", "sampel_validasi_terisi"),
]


def build_excel(tables: dict) -> bytes:
    buf = io.BytesIO()
    added = set()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for nama_sheet, kunci in URUTAN_SHEET:
            tabel = tables.get(kunci)
            if isinstance(tabel, pd.DataFrame) and not tabel.empty:
                _tulis_sheet(xw, nama_sheet, tabel)
                added.add(nama_sheet[:31])
        for kunci, tabel in tables.items():  # tabel lain (termasuk edom_bersih) ikut ter-export
            if isinstance(tabel, pd.DataFrame) and not tabel.empty and kunci.replace("_", " ")[:31] not in added \
                    and kunci not in [k for _, k in URUTAN_SHEET]:
                try:
                    _tulis_sheet(xw, kunci, tabel)
                except Exception:
                    pass
        if not xw.sheets:
            pd.DataFrame({"kosong": []}).to_excel(xw, sheet_name="Kosong", index=False)
    return buf.getvalue()


def build_csv(tables: dict, name: str) -> bytes:
    tabel = tables.get(name)
    if tabel is None:
        raise KeyError(name)
    return tabel.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
