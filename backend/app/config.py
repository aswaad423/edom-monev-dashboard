"""Konfigurasi analisis EDOM — dipindah dari Sel 2 notebook (tanpa Google Drive/Colab)."""
from dataclasses import dataclass

SEED_DEFAULT = 42
K_TOPIK_DEFAULT = 4
SEEDS_UJI = [0, 21, 77, 100, 123]
MODEL_EMBEDDING = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

N_BUTIR = 15  # Q1..Q15 = butir resmi; Q16 (bila ada) dianalisis terpisah
MIN_ISIAN_DEFAULT = 5
SKOR_BAIK = 3.40
SKOR_SANGAT_BAIK = 4.20

TEKS_PERTANYAAN = {
    "Q1": "Dosen menyampaikan tujuan/capaian pembelajaran mata kuliah",
    "Q2": "Dosen menyampaikan ruang lingkup materi pembelajaran",
    "Q3": "Dosen menyampaikan pentingnya mata kuliah terhadap kompetensi lulusan",
    "Q4": "Dosen menyampaikan kegiatan yang harus dilakukan mahasiswa dalam proses pembelajaran",
    "Q5": "Dosen menggunakan media pembelajaran selama perkuliahan",
    "Q6": "Dosen menyampaikan sumber acuan yang dirujuk dalam perkuliahan (buku teks, buku elektronik, jurnal, dll.)",
    "Q7": "Dosen menyampaikan tugas-tugas yang harus diselesaikan dalam perkuliahan",
    "Q8": "Dosen menjelaskan tentang cara penilaian hasil pembelajaran",
    "Q9": "Dosen menjelaskan aspek/komponen penilaian",
    "Q10": "Dosen menjelaskan tata tertib (aturan kehadiran, etika, sanksi) dalam proses perkuliahan",
    "Q11": "Dosen memberikan tanggapan terhadap pertanyaan dan pendapat mahasiswa dengan baik",
    "Q12": "Dosen melakukan umpan balik terhadap hasil tugas dan nilai ujian mahasiswa",
    "Q13": "Kesesuaian materi pembelajaran dan tugas dengan Rencana Pembelajaran Semester (RPS)",
    "Q14": "Kesesuaian soal ujian dengan materi yang disampaikan dosen",
    "Q15": "Kepedulian dosen terhadap kesulitan mahasiswa",
    "Q16": "Secara umum, tingkat kepuasan terhadap layanan pembelajaran yang diterima",
}

DIMENSI = {
    "Kejelasan tujuan dan kegiatan": ["Q1", "Q2", "Q3", "Q4"],
    "Media dan sumber belajar": ["Q5", "Q6"],
    "Tugas, penilaian, tata tertib": ["Q7", "Q8", "Q9", "Q10"],
    "Interaksi dan umpan balik": ["Q11", "Q12", "Q15"],
    "Kesesuaian RPS dan ujian": ["Q13", "Q14"],
}

# Koreksi manual bawaan notebook (Sel 5). Kosong = tanpa koreksi tambahan.
KOREKSI_MK_FINAL = {
    "Kuliah Praktik": "Kerja Praktik",
    "Pemrograman Dasar": "Pemrograman",
}
KATA_MK = {
    "minning": "mining", "pararel": "paralel", "organjsasi": "organisasi",
    "rekaya": "rekayasa", "sitem": "sistem", "pemograman": "pemrograman",
    "praktek": "praktik", "wireles": "wireless",
}
SINONIM_MK = {
    "cyber security": "keamanan data dan informasi",
    "pembelajaran mesin": "machine learning",
    "sistem temu kembali": "sistem temu kembali informasi",
}
KOREKSI_DOSEN_FINAL = {
    "Adha Mashur Sajiah, M.Eng.": "Adha Mashur Sajiah, S.T., M.Eng.",
    "Adha Mashur Sajiah, M. Eng.": "Adha Mashur Sajiah, S.T., M.Eng.",
    "Adha mashur sajiah, M.Eng.": "Adha Mashur Sajiah, S.T., M.Eng.",
    "Adha Mashur Sajiah, M.Eng": "Adha Mashur Sajiah, S.T., M.Eng.",
    "Adha Mashur Sajiah, S.T., M.Eng.": "Adha Mashur Sajiah, S.T., M.Eng.",
    "Adha Masur Sajiah S.T.,M.Eng": "Adha Mashur Sajiah, S.T., M.Eng.",
    "Asa Haru Wibowo": "Asa Hari Wibowo",
    "Asa Hari Wibowo": "Asa Hari Wibowo",
    "Ilham Julian Effendi": "Ilham Julian Efendi, S.T., M.T.",
    "Ilham Julian Effendy": "Ilham Julian Efendi, S.T., M.T.",
    "Ilham Julian Efendi, S.T., M.T.": "Ilham Julian Efendi, S.T., M.T.",
}

NAMA_TOPIK_MANUAL = {
    0: "Pengalaman dan manfaat pembelajaran",
    1: "Kejelasan instruksi dan penyampaian dosen",
    2: "Kemudahan memahami materi",
    3: "Pemahaman konsep dan materi perkuliahan",
}


@dataclass
class AnalysisConfig:
    seed: int = SEED_DEFAULT
    k_topik: int = K_TOPIK_DEFAULT
    min_isian: int = MIN_ISIAN_DEFAULT
    n_boot: int = 1000  # notebook: 2000; web dibuat 1000 agar respons lebih cepat
    batas_kelengkapan: float = 80.0
    hapus_isian_ganda: bool = True
    enable_clustering: bool = False  # MPNet berat; aktifkan hanya bila perlu
