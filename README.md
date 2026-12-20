# Deploy EDOM Monev — React.js + FastAPI

Web app dari notebook `EDOM_Monev_Analysis_Revisi (3).ipynb`: unggah dataset MONEV
(CSV/Excel) → analisis skor & komentar → dashboard + ekspor Excel/CSV/ringkasan.

| Bagian | Isi |
|---|---|
| `backend/app/prep.py` | Baca file, deteksi kolom, penyeragaman nama MK/dosen, skor/predikat, isian ganda (Sel 3–6) |
| `backend/app/stats.py` | Bootstrap CI per mahasiswa, per aspek/dimensi, Cronbach's Alpha, Q16, per MK/dosen/kelas (Sel 7–10) |
| `backend/app/text_rules.py` + `findings.py` | Sensor identitas, normalisasi slang, keluhan/saran & tema berbasis aturan, prioritas, rekomendasi, sampel validasi + uji kesesuaian (Sel 11–17) |
| `backend/app/clustering.py` | MPNet + K-Means topik komentar (Sel 18–20) — **opsional, lazy** |
| `backend/app/export.py` | Excel multi-sheet + CSV per tabel + `ringkasan_akhir.txt` (Sel 21–22) |
| `frontend/` | React + Vite: upload, dashboard 6 tab, grafik CI/batang, tabel, unduh hasil |
| `Dockerfile` | Build frontend → disajikan FastAPI dalam satu image |

Notebook asli tetap di folder ini sebagai referensi; tidak diubah.

## Jalan lokal (tanpa Docker)

Butuh Python 3.11+ (`py`) dan Node.js 18+.

```bat
run_dev.bat
```

- Frontend: http://localhost:5173
- Backend API + dokumentasi: http://localhost:8000/docs

Atau manual:

```powershell
py -3 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
# terminal lain:
cd frontend; npm install; npm run dev
```

Klik **Muat Data Demo** untuk mencoba dengan data sintetis berbentuk MONEV asli
(tanpa data mahasiswa asli), atau unggah CSV/XLSX Anda.

## Jalan dengan Docker (produksi)

```powershell
docker build -t edom-app .
docker run --rm -p 8000:8000 edom-app
# atau:
docker compose up --build
```

Buka http://localhost:8000 — frontend hasil build diserve FastAPI dari `/`.
Di Render/Railway/Fly.io, deploy dari repo ini: platform membaca `Dockerfile`
dan memberi env `PORT` (sudah dipakai di CMD).

## Format file yang diterima

Kolom seperti notebook: `No, NIM, Nama, MK, Dosen, Q1..Q15, Komentar & Saran (*Wajib), Rata-rata, Predikat`
(Q16 dan kolom Semester/Rata-rata/Predikat opsional — bila tidak ada, bagian terkait dilewati).
Bila berkas belum punya kolom Semester/Tahun Ajaran, isi label semester per berkas di UI
(mis. `2025-2` otomatis dinormalkan menjadi `20252`); beberapa berkas bisa diunggah sekaligus.

## API

| Endpoint | Keterangan |
|---|---|
| `GET /api/health` | Status + ketersediaan library clustering |
| `POST /api/analyze` | multipart `file` + opsi (`min_isian`, `n_boot`, `hapus_isian_ganda`, `enable_clustering`, …) → JSON dashboard |
| `POST /api/analyze-banyak` | multipart `files` (bisa >1 berkas, mis. antar-semester) → digabung otomatis lalu dianalisis |
| `POST /api/demo` | Analisis data demo sintetis |
| `GET /api/sample-csv` | Unduh CSV demo |
| `GET /api/jobs/{id}/export/excel` | `laporan_EDOM.xlsx` (multi-sheet) |
| `GET /api/jobs/{id}/export/ringkasan` | `ringkasan_akhir.txt` |
| `GET /api/jobs/{id}/export/csv/{tabel}` | CSV per tabel, mis. `hasil_per_aspek` |
| `POST /api/jobs/{id}/laporan-ai` | Buat laporan naratif AI dari hasil analisis (fallback template lokal bila API key belum diatur) |
| `GET /api/jobs/{id}/export/laporan-ai` | Unduh laporan naratif `.md` |
| `GET /api/jobs/{id}/export/laporan-ai-pdf` | Unduh laporan naratif `.pdf` |
| `POST /api/jobs/{id}/tetapkan-semester` | Beri label tahun ajaran pada data tanpa kolom Semester lalu hitung ulang |

## Laporan AI (opsional)

Tab **Laporan AI** membuat laporan naratif dari data agregat hasil analisis.
Cara tercepat mengaktifkan AI tanpa mengubah pengaturan server: buka tab **Laporan AI**,
tempel API key Gemini (gratis dari https://aistudio.google.com/apikey) di kotak
**Aktifkan AI Gemini**, lalu klik **Aktifkan AI**. Kunci disimpan di browser
(`localStorage`) dan hanya dikirim ke server saat laporan dibuat.

Alternatif lewat environment variable server (mis. Railway/Render):

- `GEMINI_API_KEY` — memakai Google Gemini (model default `gemini-2.5-flash`)
- `OPENAI_API_KEY` atau `AI_API_KEY` — memakai endpoint OpenAI-compatible (default `https://api.openai.com/v1`, model `gpt-4o-mini`)
- Opsional: `AI_MODEL`, `AI_BASE_URL`, `GEMINI_MODEL`, `OPENAI_MODEL`

Tanpa API key, fitur tetap berjalan dalam mode template lokal dari angka hasil analisis.
Data yang dikirim ke AI hanya agregat (tanpa NIM/nama mahasiswa).

Hasil analisis disimpan di memori server (±1 jam, env `JOB_TTL_DETIK`) hanya
untuk keperluan unduh ekspor. Batas ukuran upload: env `MAX_UPLOAD_MB` (default 10).

## Topik komentar (default: CSV hasil notebook)

Halaman **Topik Komentar** membaca hasil siap pakai dari folder `data/` tanpa
menghitung ulang MPNet di server:

- `data/topik_profil.csv` — nama topik, jumlah komentar, persen, rata-rata skor, kata kunci
- `data/topik_sensitivitas_k.csv` — uji sensitivitas jumlah cluster K
- `data/topik_stabilitas_seed.csv` — stabilitas antar-seed (ARI)
- `data/evaluasi_model.csv` — ringkasan model, silhouette cosine, rata-rata ARI
- `data/topik_komentar_representatif.csv` (opsional) — tiga komentar representatif per topik

Keempat berkas ikut tersalin ke image Docker (`COPY data ./data`) dan bisa
diarahkan lewat env `TOPIK_DATA_DIR`. Hasil notebook: 4 topik berukuran
112 / 78 / 88 / 34 komentar, silhouette 0.162, rata-rata ARI 0.930, dengan
catatan bahwa silhouette di bawah 0,25 berarti pengelompokan masih kasar.
Kolom `Unnamed:`/kosong pada CSV sumber otomatis diabaikan saat dibaca.

## Clustering topik (opsional, berat)

Sel 18–20 memakai `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`
(+ torch, model ~1 GB). **Tidak termasuk image default** agar deploy ringan;
tanpanya clustering berstatus `disabled/failed` dengan alasan jelas, analisis
inti tetap jalan penuh.

Untuk mengaktifkannya, buat image khusus:

```dockerfile
FROM python:3.12-slim
COPY backend/requirements.txt backend/requirements-optional.txt ./
RUN pip install -r requirements.txt -r requirements-optional.txt
# ... lalu samakan dengan Dockerfile utama, dan centang "Clustering MPNet" di UI
```

Perlu RAM/container besar dan unduhan model saat pertama kali jalan.

## Privasi & batasan (sama seperti notebook)

- NIM/nama mahasiswa **tidak** dikirim ke frontend: diganti pseudonim `R001…`,
  komentar disensor `[NIM]/[NAMA]/[DOSEN]/[EMAIL]/[NOMOR]`.
- Temuan prioritas tinggi memakai kode `Dosen-001…`; tabel per-dosen memakai
  nama asli **hanya untuk evaluasi internal** — bukan peringkat kinerja.
- File Excel ekspor memuat nama dosen + ID pseudonim: perlakukan sebagai **PRIVAT**,
  periksa sebelum dibagikan.
- Deteksi keluhan/saran berbasis aturan kata kunci; uji di tab “Kualitas & Validasi”
  adalah kesesuaian antar-aturan otomatis, **bukan validasi manusia**.
- Kelompok kecil (< `min_isian`, default 5) bersifat indikatif dan tanpa CI.
