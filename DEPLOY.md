# Deploy ke Render / Railway

Kode sudah siap: satu `Dockerfile` (build React → diserve FastAPI), app bind
`0.0.0.0:$PORT` (`Dockerfile:19`), health check di `/api/health`
(`backend/app/main.py:49`). Tinggal sambungkan repo — langkah login/klik
akun hanya bisa dilakukan pemilik akun.

> **Catatan privasi.** Notebook dan dataset MONEV berisi data mahasiswa/dosen;
> repo saat ini publik, jadi perlakukan isi notebook dan data dengan hati-hati.

## Opsi A — Render (gratis, ada `render.yaml`)

1. Push folder ini ke GitHub (repo publik atau private sesuai kebutuhan).
2. Buka https://dashboard.render.com → **New → Blueprint**.
3. Pilih repo ini → Render membaca `render.yaml` (service `edom-monev-dashboard`,
   runtime Docker, plan free, health check `/api/health`) → **Apply**.
4. Tunggu build selesai (±5–10 menit pertama), lalu buka URL
   `https://edom-monev-dashboard.onrender.com`.

Catatan Render free: service tidur bila tidak ada trafik (bangun ±1 menit),
RAM terbatas — analisis inti (pandas/scikit-learn) cukup, clustering MPNet
tidak terpasang secara default.

## Opsi B — Railway (ada `railway.toml`)

1. Push folder ini ke GitHub (repo publik atau private sesuai kebutuhan).
2. Buka https://railway.app → **New Project → Deploy from GitHub repo**.
3. Pilih repo ini. Railway membaca `railway.toml` + `Dockerfile`, port dari env `PORT` otomatis.
4. Di service → **Settings → Networking → Generate Domain**, buka domain yang diberikan.

Catatan Railway: tidak ada plan permanen gratis (trial/kredit), tapi deploy dan
build biasanya lebih cepat daripada Render free.

## Setelah online — cek

```text
GET  https://<domain>/api/health      → {"status":"ok", ...}
POST https://<domain>/api/demo        → JSON dashboard (data sintetis)
GET  https://<domain>/                  → dashboard React
```

Di dashboard, klik **Muat Data Demo** untuk memastikan analisis jalan di server,
baru coba **Analisis File** dengan CSV/XLSX MONEV Anda.

## Batasan yang masih berlaku

- Hasil ekspor disimpan di memori (±1 jam): restart server = job lama hilang, upload ulang.
- Satu instance cukup untuk demo/internal; untuk banyak pengguna perlu storage persisten.
- Clustering MPNet tidak termasuk image default (`backend/requirements-optional.txt`).
- Laporan AI memakai env `GEMINI_API_KEY` atau `OPENAI_API_KEY`/`AI_API_KEY` (opsional); tanpa itu laporan memakai template lokal.
