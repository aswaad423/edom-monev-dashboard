"""Aturan teks komentar — porting Sel 12-13 notebook (penyensoran, slang, keluhan/saran, tema)."""
import re

# Kata negasi (tidak/belum/kurang/bukan) SENGAJA tidak masuk STOP.
STOP = set("""
yang dan di ke dari untuk dengan pada dalam ini itu juga sangat serta
agar sehingga karena tetapi namun atau adalah akan telah sudah dapat bisa
lebih saat ketika oleh para kami saya kita mereka beliau bapak ibu pak
selama secara setiap tiap ada jadi mata kuliah matakuliah perkuliahan
dosen mahasiswa nya terima kasih sebagai seperti terhadap mengenai
terkait tentang maupun yaitu hanya masih benar cukup selalu
""".split())

KAMUS_SLANG = {
    "gk": "tidak", "gak": "tidak", "gda": "tidak", "tdk": "tidak", "ga": "tidak",
    "ndak": "tidak", "enggak": "tidak", "nggak": "tidak", "bgt": "sangat",
    "banget": "sangat", "yg": "yang", "dgn": "dengan", "bnyk": "banyak",
    "byk": "banyak", "dpt": "dapat", "utk": "untuk", "mhs": "mahasiswa",
    "mk": "matakuliah", "klo": "kalau", "kl": "kalau", "sdh": "sudah",
    "blm": "belum", "tp": "tetapi", "krg": "kurang", "sm": "sama",
    "aja": "saja", "udh": "sudah",
}

KOSONGAN = re.compile(
    r"^(?:[-.\s]+|tidak ada|ga ada|gak ada|belum ada|nihil|ok|oke|baik|cukup|"
    r"sudah baik|terima kasih|semoga bermanfaat|lanjutkan|good|mantap)[\s.!]*$",
    re.I,
)


def _pola_kata(series):
    vals = {" ".join(str(v).split()) for v in series.dropna() if str(v).strip()}
    return [r"\b" + re.escape(v) + r"\b"
            for v in sorted(vals, key=len, reverse=True)
            if len(v) > 2 and v.lower() != "nan"]


def buat_penyensor(raw, col_nim=None, col_nama=None, col_dosen=None):
    """Sensor NIM/nama/email/nomor agar tidak bocor ke API/frontend (Sel 12)."""
    r_nim = r_nama = r_dosen = None
    if col_nim and col_nim in raw:
        nims = {re.sub(r"\s+", "", str(v)) for v in raw[col_nim].dropna() if str(v).strip()}
        pola = [re.escape(v) for v in sorted(nims, key=len, reverse=True) if v.lower() != "nan"]
        if pola:
            r_nim = re.compile("|".join(pola), re.I)
    if col_nama and col_nama in raw:
        pola = _pola_kata(raw[col_nama])
        if pola:
            r_nama = re.compile("|".join(pola), re.I)
    if col_dosen and col_dosen in raw:
        pola = _pola_kata(raw[col_dosen])
        if pola:
            r_dosen = re.compile("|".join(pola), re.I)

    def sensor(teks):
        t = str(teks)
        if r_nim:
            t = r_nim.sub("[NIM]", t)
        if r_nama:
            t = r_nama.sub("[NAMA]", t)
        if r_dosen:
            t = r_dosen.sub("[DOSEN]", t)
        t = re.sub(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[EMAIL]", t, flags=re.I)
        t = re.sub(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)", "[NOMOR]", t)
        return " ".join(t.split())

    return sensor


def bersihkan(teks):
    """Normalisasi untuk frekuensi kata/TFIDF: tanpa stemming, negasi dipertahankan."""
    t = str(teks).lower()
    t = re.sub(r"\[(nim|nama|dosen|email|nomor)\]", " ", t, flags=re.I)
    t = re.sub(r"[^a-z\s]", " ", t)
    hasil = []
    for kata in t.split():
        kata = KAMUS_SLANG.get(kata, kata)
        if len(kata) > 2 and kata not in STOP:
            hasil.append(kata)
    return " ".join(hasil)


def normalisasi_slang(teks):
    return " ".join(KAMUS_SLANG.get(w, w) for w in str(teks).lower().split())


POLA_NETRAL = [re.compile(p) for p in [
    r"\bterkait (?:\w+ )?(?:kendala|masalah|kesulitan)\b",
    r"\b(?:memaklumi|memahami|memaafkan|menerima|mengerti) (?:\w+ ){0,3}kekurangan\b",
    r"\b(?:bukan|tidak|tak) (?:yang )?(?:terlalu|begitu|sangat) \w+",
    r"\bkurang lebih\b",
    r"\b(?:tidak|tak|belum) (?:ada|pernah) (?:\w+ )?(?:kendala|masalah|keluhan|kekurangan|saran|kesulitan)\b",
    r"\b(?:tidak|tak) (?:ada )?(?:yang )?(?:perlu|harus) (?:diperbaiki|ditambah|diubah|dikurangi)\b",
    r"\b(?:tidak|tak) (?:terlalu |begitu |sampai |ikut )?(?:kaku|membebani|berat|sulit|susah|monoton|membosankan|menegangkan|menakutkan|menyulitkan)\b",
    r"\btidak hanya\b",
    r"\b(?:tidak|tak) pernah (?:telat|terlambat|absen|kosong|lupa)\b",
    r"\b(?:saat|ketika|jika|bila|kalau|apabila)\s+(?:\w+\s+)?(?:menemui|mengalami|menghadapi|ada|menemukan)\s+(?:\w+\s+)?(?:kendala|masalah|kesulitan)\b",
    r"\bsolusi (?:atas |dari |untuk |terhadap )?(?:\w+ )?(?:masalah|kendala|kesulitan)\b",
    r"\b(?:membantu|memudahkan) (?:\w+ )?(?:mengatasi|menyelesaikan|memecahkan) (?:\w+ )?(?:masalah|kendala|kesulitan)\b",
    r"\bsaran (?:dan )?(?:solusi|arahan|masukan)\b",
    r"\b(?:memberi|memberikan|berikan|diberi|diberikan|menerima|mau menerima|terbuka (?:untuk|terhadap)|menampung) (?:\w+ )?(?:saran|masukan|kritik)\b",
]]

KELUHAN_RE = re.compile(
    r"\b(?:kurang(?:nya)?|sulit|susah|kesulitan|terlalu|lambat|kendala(?:nya)?|terkendala|bermasalah|"
    r"terlambat|telat|jarang|minim|bingung|kekurangan|terburu|membosankan|monoton|bising|"
    r"mengecewakan|kecewa|keberatan|mengganggu|rusak|gangguan|(?:sering|selalu) putus|usang|ketinggalan zaman|"
    r"belum (?:jelas|paham|maksimal|optimal|merata|sesuai|cukup|memadai|ada)|"
    r"(?:tidak|tak) (?:ada |terlalu |begitu |cukup )?(?:jelas|efektif|kondusif|tersampaikan|paham|"
    r"mengerti|dimengerti|dipahami|sesuai|merata|adil|transparan|tepat|memadai|maksimal|optimal|"
    r"nyaman|praktik|feedback|umpan|referensi|fasilitas|interaktif|lancar|stabil|fokus|"
    r"dijelaskan|diberi|diberikan|waktu|update|relevan|mengikuti|berkembang))\b")

SARAN_RE = re.compile(
    r"\b(?:semoga|sebaiknya|hendaknya|alangkah|diharapkan|berharap|harapan|harap|mohon|tolong|"
    r"usul(?:an)?|dipertimbangkan|perlu|ditingkatkan|tingkatkan|diperbaiki|perbaiki|"
    r"ditambahkan|tambahkan|penambahan|dikurangi|kurangi|"
    r"saran (?:saya|kami|untuk)|sebagai (?:saran|masukan)|masukan (?:saya|kami|untuk)|"
    r"(?:dibuat|dibikin|dilakukan|diadakan|diberikan|diperbanyak) (?:\w+ ){0,2}lebih (?:\w+ ){0,2}lagi)\b")

PERTAHANKAN_RE = re.compile(r"\b(?:tetap|terus|pertahankan|dipertahankan|konsisten|jangan berubah|seperti ini|seperti sekarang)\b")
PERBAIKAN_RE = re.compile(r"\b(?:lebih|perlu|ditingkatkan|tingkatkan|diperbaiki|perbaiki|ditambah|tambahkan|dikurangi|kurangi)\b")

PEMISAH = re.compile(
    r"(?<=[.!?;])\s+|\n+|"
    r"(?=\b(?:namun|tetapi|tapi|hanya saja|sayangnya|meskipun|walaupun|semoga|sebaiknya|diharapkan|"
    r"saran (?:saya|kami|untuk)|sebagai (?:saran|masukan)|masukan (?:saya|kami|untuk))\b)", flags=re.I)

# Urutan = prioritas (spesifik dulu, "metode" terakhir karena paling umum).
TEMA = [
    ("Fasilitas dan lingkungan kelas", re.compile(
        r"\b(?:fasilitas|ruang(?:an)?|suasana kelas|kondusif|ac|proyektor|infokus|wifi|wi-fi|internet|"
        r"jaringan|sinyal|laptop|komputer|alat|bising|panas|banyak orang|kapasitas|sempit|penuh|listrik)\b")),
    ("Jadwal, kehadiran, dan mode kuliah", re.compile(
        r"\b(?:jadwal|malam|pagi|jam|durasi|waktu|terlambat|telat|kehadiran|hadir|absen|pertemuan|kosong|"
        r"masuk|online|daring|zoom|tatap muka|offline|luring|pengganti|sks|semester pendek)\b")),
    ("Praktik dan studi kasus", re.compile(
        r"\b(?:praktik|praktikum|studi kasus|hands.?on|implementasi|coding|kode program|simulasi|demo|langsung)\b")),
    ("Tugas dan beban belajar", re.compile(
        r"\b(?:tugas|beban|deadline|tenggat|laporan|project|projek|proyek|kuis|ujian|uts|uas|soal)\b")),
    ("Penilaian dan umpan balik", re.compile(
        r"\b(?:nilai|penilaian|evaluasi|feedback|umpan balik|transparan|kunci jawaban|remedial|adil|rubrik)\b")),
    ("Interaksi dan sikap dosen", re.compile(
        r"\b(?:interaksi|komunikasi|toleransi|toleran|tegas|ramah|galak|sabar|responsif|respon|menanggapi|"
        r"bertanya|diskusi|bimbingan|sikap|perhatian)\b")),
    ("Materi dan media pembelajaran", re.compile(
        r"\b(?:material|bahan ajar|slide|ppt|modul|referensi|buku|kurikulum|relevan|mengikuti zaman|"
        r"ketinggalan|berbobot|terbaru|update|kedalaman|dangkal|rps)\b")),
    ("Administrasi dan dukungan", re.compile(
        r"\b(?:administrasi|birokrasi|izin|surat|perizinan|akses data|pengambilan data)\b")),
    ("Metode dan penyampaian materi", re.compile(
        r"\b(?:penjelasan|menjelaskan|dijelaskan|penyampaian|disampaikan|menyampaikan|tersampaikan|dipahami|"
        r"dimengerti|paham|mengerti|serap|diserap|metode|cara mengajar|gaya mengajar|mengajar|materi|contoh|"
        r"santai|kaku|cepat|lambat|terburu|jelas|rinci|detail|konsep|teori)\b")),
]
TEMA_UMUM = "Umum (tanpa objek jelas)"


def pecah_klausa(teks, min_kata=3):
    t = re.sub(r"\s+", " ", str(teks)).strip()
    return [b.strip(" ,") for b in PEMISAH.split(t) if b and len(b.split()) >= min_kata]


def hapus_netral(s):
    for p in POLA_NETRAL:
        s = p.sub(" ", s)
    return s


def klasifikasi_segmen(segmen, konteks=""):
    """-> (jenis, tema_utama, tema_semua, dapat_ditindaklanjuti, tema_dari_konteks)."""
    s = normalisasi_slang(segmen)
    bersih_ = hapus_netral(s)
    keluhan = bool(KELUHAN_RE.search(bersih_))
    saran = bool(SARAN_RE.search(bersih_))
    if not (keluhan or saran):
        return None, None, [], False, False
    if saran and not keluhan and PERTAHANKAN_RE.search(bersih_) and not PERBAIKAN_RE.search(bersih_):
        return "Pertahankan", None, [], False, False
    tema = [n for n, p in TEMA if p.search(s)]
    dari_konteks = False
    if not tema and konteks and not re.search(r"\bsemoga\b", s):
        k = normalisasi_slang(konteks)
        tema = [n for n, p in TEMA if p.search(k)]
        dari_konteks = bool(tema)
    jenis = "Keluhan & Saran" if (keluhan and saran) else ("Keluhan" if keluhan else "Saran")
    if tema:
        return jenis, tema[0], tema, True, dari_konteks
    return jenis, TEMA_UMUM, [], False, False


def klasifikasi_otomatis(teks):
    """Versi Sel 17 (label 'Keluhan dan Saran') untuk uji kesesuaian otomatis."""
    t = str(teks or "")
    keluhan = bool(KELUHAN_RE.search(t))
    saran = bool(SARAN_RE.search(t))
    if keluhan and saran:
        return "Keluhan dan Saran"
    if keluhan:
        return "Keluhan"
    if saran:
        return "Saran"
    return "Bukan"
