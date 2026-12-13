"""Data sintetis berbentuk MONEV EDOM asli, untuk mencoba app tanpa data privat."""
import numpy as np
import pandas as pd

MK_DOSEN = [
    ("Struktur Data", ["Dr. Andi Pratama, S.T., M.T.", "Dr. Andi Pratama, S.T., M.T."]),
    ("Data Mining", ["Dr. Natalis Ransi, S.Si., M.Cs.", "Natalis Ransi"]),
    ("Sistem Digital", ["Ir. Subardin, S.T., M.T."]),
    ("Kuliah Praktik", ["Budi Santoso, S.T., M.Kom."]),
    ("Kerja Praktik", ["Budi Santoso, M.Kom."]),
    ("Data Minning", ["Dewi Lestari, S.Kom., M.Si."]),
    ("Data Mining", ["Dewi Lestari, S.Kom., M.Si."]),
]

KOMENTAR_BAIK = [
    "Pembelajaran berjalan dengan baik dan materi mudah dipahami.",
    "Dosen menjelaskan materi dengan jelas dan memberikan banyak contoh.",
    "Kuliahnya sangat membantu, metode mengajarnya enak diikuti.",
    "Sudah baik, pertahankan penyampaian materinya seperti ini.",
    "Materi yang disampaikan menambah wawasan mengenai penerapan konsep.",
]
KOMENTAR_KELUHAN = [
    "Penyampaian materi terlalu cepat sehingga sulit dipahami.",
    "Kurang contoh praktik, materi terasa monoton dan membosankan.",
    "Perlu ditambahkan tugas praktik agar lebih paham, jadwalnya sering terlambat.",
    "Saran saya sebaiknya feedback tugas diperbaiki, nilai belum jelas kapan keluar.",
    "Suasana kelas kurang kondusif, ruangan panas dan proyektor sering rusak.",
    "Tugas sebaiknya diberikan lebih awal agar tidak menumpuk menjelang ujian.",
]


def demo_dataframe(seed=42, n_mahasiswa=36, per_mahasiswa=(3, 6)):
    rng = np.random.default_rng(seed)
    rows, no = [], 0
    for m in range(1, n_mahasiswa + 1):
        nim, nama = f"2025{m:04d}", f"Mahasiswa Uji {m:03d}"
        for _ in range(int(rng.integers(per_mahasiswa[0], per_mahasiswa[1] + 1))):
            mk, dosen_list = MK_DOSEN[int(rng.integers(len(MK_DOSEN)))]
            dosen = dosen_list[int(rng.integers(len(dosen_list)))]
            no += 1
            rendah_flag = rng.random() < 0.18
            if rendah_flag:
                qs = rng.choice([1, 2, 3, 3, 4], size=15, p=[.08, .15, .32, .30, .15])
                komentar = KOMENTAR_KELUHAN[int(rng.integers(len(KOMENTAR_KELUHAN)))]
            else:
                qs = rng.choice([3, 4, 4, 5, 5, 5], size=15)
                komentar = KOMENTAR_BAIK[int(rng.integers(len(KOMENTAR_BAIK)))]
            if rng.random() < 0.08:
                komentar = ""
            row = {"No": no, "NIM": nim, "Nama": nama, "MK": mk, "Dosen": dosen}
            row.update({f"Q{i + 1}": int(v) for i, v in enumerate(qs)})
            row["Komentar & Saran (*Wajib)"] = komentar
            row["Rata-rata"] = round(float(np.mean(qs)), 2)
            m_r = row["Rata-rata"]
            row["Predikat"] = ("Sangat Baik" if m_r > 4.2 else "Baik" if m_r > 3.4 else
                               "Cukup Baik" if m_r > 2.6 else "Kurang Baik" if m_r > 1.8 else "Tidak Baik")
            rows.append(row)
    return pd.DataFrame(rows, dtype=object)
