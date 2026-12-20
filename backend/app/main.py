"""FastAPI: upload MONEV -> analisis EDOM -> JSON untuk React; ekspor Excel/CSV/TXT."""
import importlib.util
import os
import tempfile
import time
import uuid

import pandas as pd

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from .ai_report import ai_status, generate_laporan
from .analysis import analyze_dataframe
from .config import AnalysisConfig
from .demo import demo_dataframe
from .export import build_csv, build_excel
from .pdf_report import markdown_ke_pdf
from .prep import (AnalysisError, daftar_semester, filter_semester, label_semester_berkas,
                   load_dataframe, normalisasi_semester)
from .topik_csv import load_topik_csv

MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "10"))
JOB_TTL_DETIK = int(os.environ.get("JOB_TTL_DETIK", "3600"))

app = FastAPI(title="EDOM Monev Dashboard API",
              description="Analisis EDOM/Monev pembelajaran dari notebook: skor Q1-Q15, komentar, keluhan/saran berbasis aturan. Clustering MPNet opsional.",
              version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("FRONTEND_ORIGINS", "*").split(",")],
    allow_methods=["*"], allow_headers=["*"])

_jobs: dict = {}


def _clean_jobs():
    now = time.time()
    for jid in [k for k, v in list(_jobs.items()) if now - v["created"] > JOB_TTL_DETIK]:
        del _jobs[jid]


def _run(raw, cfg: AnalysisConfig, filename: str, is_demo: bool, semester: str | None = None):
    raw_penuh = raw.copy()
    opsi_semester = daftar_semester(raw_penuh)
    raw_analisis = raw_penuh
    if semester:
        raw_analisis = filter_semester(raw_penuh, semester)
        if raw_analisis.empty:
            raise HTTPException(
                status_code=422,
                detail=f"Tidak ada data untuk semester/tahun ajaran '{semester}'.")
    try:
        payload, tables, ringkasan = analyze_dataframe(
            raw_analisis, cfg, filename=filename, is_demo=is_demo)
    except AnalysisError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    payload["semester"] = {
        "options": opsi_semester,
        "active": semester or None,
        "has_data": bool(opsi_semester),
    }
    _clean_jobs()
    _jobs[payload["job_id"]] = {
        "tables": tables, "ringkasan": ringkasan, "created": time.time(),
        "raw": raw_penuh, "cfg": cfg, "filename": filename, "is_demo": is_demo,
        "payload": payload,
    }
    return payload


@app.get("/api/health")
def health():
    topik_csv = load_topik_csv()
    return {
        "status": "ok",
        "clustering_available": importlib.util.find_spec("sentence_transformers") is not None,
        "clustering_default": "disabled (hasil topik default dibaca dari CSV notebook di data/)",
        "topik_csv_available": topik_csv.get("status") == "ok",
        "topik_default": "csv_notebook",
        "max_upload_mb": MAX_UPLOAD_MB,
        "ai": ai_status(),
    }


@app.post("/api/analyze")
def analyze(
    file: UploadFile = File(...),
    seed: int = Form(42),
    k_topik: int = Form(4),
    min_isian: int = Form(5),
    n_boot: int = Form(1000),
    batas_kelengkapan: float = Form(80.0),
    hapus_isian_ganda: bool = Form(True),
    enable_clustering: bool = Form(False),
    semester: str = Form(""),
    semester_berkas: str = Form(""),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".csv", ".xlsx", ".xls"):
        raise HTTPException(status_code=422, detail="Format file harus .csv, .xlsx, atau .xls.")
    data = file.file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File melebihi {MAX_UPLOAD_MB} MB.")
    if not data:
        raise HTTPException(status_code=422, detail="File kosong.")
    try:
        raw = load_dataframe(data, file.filename or "data")
    except AnalysisError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    raw = label_semester_berkas(raw, semester_berkas)
    cfg = AnalysisConfig(seed=seed, k_topik=k_topik, min_isian=min_isian,
                         n_boot=max(100, min(n_boot, 5000)), batas_kelengkapan=batas_kelengkapan,
                         hapus_isian_ganda=hapus_isian_ganda, enable_clustering=enable_clustering)
    return _run(raw, cfg, filename=file.filename or "data", is_demo=False,
                semester=semester.strip() or None)


@app.post("/api/analyze-banyak")
def analyze_banyak(
    files: list[UploadFile] = File(...),
    seed: int = Form(42),
    k_topik: int = Form(4),
    min_isian: int = Form(5),
    n_boot: int = Form(1000),
    batas_kelengkapan: float = Form(80.0),
    hapus_isian_ganda: bool = Form(True),
    enable_clustering: bool = Form(False),
    semester: str = Form(""),
    semester_berkas: list[str] = Form([]),
):
    """Gabungkan beberapa berkas CSV/Excel (mis. antar-semester) lalu analisis bersama."""
    if not files:
        raise HTTPException(status_code=422, detail="Pilih minimal satu berkas.")
    frames, nama_berkas = [], []
    total = 0
    for idx, f in enumerate(files):
        ext = os.path.splitext(f.filename or "")[1].lower()
        if ext not in (".csv", ".xlsx", ".xls"):
            raise HTTPException(status_code=422, detail=f"Format file '{f.filename}' harus .csv, .xlsx, atau .xls.")
        data = f.file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1)
        if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"File '{f.filename}' melebihi {MAX_UPLOAD_MB} MB.")
        if not data:
            raise HTTPException(status_code=422, detail=f"File '{f.filename}' kosong.")
        total += len(data)
        if total > MAX_UPLOAD_MB * 1024 * 1024 * max(len(files), 1):
            raise HTTPException(status_code=413, detail=f"Total ukuran berkas melebihi {MAX_UPLOAD_MB} MB per file.")
        try:
            frame = load_dataframe(data, f.filename or "data")
        except AnalysisError as e:
            raise HTTPException(status_code=422, detail=f"{f.filename}: {e}") from e
        label_sem = semester_berkas[idx] if idx < len(semester_berkas) else ""
        frames.append(label_semester_berkas(frame, label_sem))
        nama_berkas.append(f.filename or "data")
    raw = pd.concat(frames, ignore_index=True, sort=False)
    cfg = AnalysisConfig(seed=seed, k_topik=k_topik, min_isian=min_isian,
                         n_boot=max(100, min(n_boot, 5000)), batas_kelengkapan=batas_kelengkapan,
                         hapus_isian_ganda=hapus_isian_ganda, enable_clustering=enable_clustering)
    label = f"{len(nama_berkas)} berkas: " + ", ".join(nama_berkas) if len(nama_berkas) > 1 else nama_berkas[0]
    return _run(raw, cfg, filename=label, is_demo=False, semester=semester.strip() or None)


@app.post("/api/demo")
def demo(enable_clustering: bool = Form(False), semester: str = Form("")):
    cfg = AnalysisConfig(enable_clustering=enable_clustering)
    return _run(demo_dataframe(), cfg, filename="data_demo_sintetis.csv", is_demo=True,
                semester=semester.strip() or None)


@app.get("/api/sample-csv")
def sample_csv():
    csv_bytes = demo_dataframe().to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
    return Response(csv_bytes, media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=data_demo_sintetis.csv"})


def _job(job_id: str):
    _clean_jobs()
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Hasil tidak ditemukan / sudah kedaluwarsa. Jalankan analisis ulang.")
    return job


@app.post("/api/jobs/{job_id}/semester")
def ganti_semester(job_id: str, semester: str = Form("")):
    """Hitung ulang hasil untuk semester/tahun ajaran tertentu dari data jobs yang sama."""
    job = _job(job_id)
    return _run(job["raw"], job["cfg"], filename=job["filename"], is_demo=job["is_demo"],
                semester=semester.strip() or None)


@app.post("/api/jobs/{job_id}/laporan-ai")
def buat_laporan_ai(job_id: str, api_key: str = Form("")):
    """Buat laporan naratif dari hasil analisis (AI bila API key tersedia, fallback lokal)."""
    job = _job(job_id)
    hasil = generate_laporan(job["payload"], api_key=api_key.strip() or None)
    job["laporan_ai"] = hasil
    return hasil


@app.post("/api/jobs/{job_id}/tetapkan-semester")
def tetapkan_semester(job_id: str, semester: str = Form("")):
    """Beri label tahun ajaran pada data yang belum punya kolom Semester, lalu hitung ulang."""
    s = normalisasi_semester(semester)
    if not s:
        raise HTTPException(status_code=422, detail="Pilih tahun ajaran/semester terlebih dahulu.")
    job = _job(job_id)
    raw = label_semester_berkas(job["raw"].copy(), s)
    return _run(raw, job["cfg"], filename=job["filename"], is_demo=job["is_demo"], semester=s)


@app.get("/api/jobs/{job_id}/export/laporan-ai")
def export_laporan_ai(job_id: str):
    job = _job(job_id)
    hasil = job.get("laporan_ai") or generate_laporan(job["payload"])
    job["laporan_ai"] = hasil
    return PlainTextResponse(
        hasil["laporan"], media_type="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="laporan_EDOM_AI.md"'})


@app.get("/api/jobs/{job_id}/export/laporan-ai-pdf")
def export_laporan_ai_pdf(job_id: str):
    job = _job(job_id)
    hasil = job.get("laporan_ai") or generate_laporan(job["payload"])
    job["laporan_ai"] = hasil
    periode = (job["payload"].get("semester") or {}).get("active")
    judul = "Laporan EDOM / Monev Pembelajaran" + (f" - Semester {periode}" if periode else "")
    pdf = markdown_ke_pdf(hasil["laporan"], judul=judul)
    return Response(
        pdf, media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="laporan_EDOM_AI.pdf"'})


@app.get("/api/jobs/{job_id}/export/excel")
def export_excel(job_id: str):
    data = build_excel(_job(job_id)["tables"])
    path = os.path.join(tempfile.gettempdir(), f"laporan_EDOM_{job_id}.xlsx")
    with open(path, "wb") as f:
        f.write(data)
    return FileResponse(path, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        filename="laporan_EDOM.xlsx")


@app.get("/api/jobs/{job_id}/export/ringkasan")
def export_ringkasan(job_id: str):
    return PlainTextResponse(_job(job_id)["ringkasan"],
                             headers={"Content-Disposition": 'attachment; filename="ringkasan_akhir.txt"'})


@app.get("/api/jobs/{job_id}/export/csv/{table}")
def export_csv(job_id: str, table: str):
    try:
        data = build_csv(_job(job_id)["tables"], table)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Tabel '{table}' tidak tersedia.") from None
    return Response(data, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{table}.csv"'})


_dist = os.environ.get("FRONTEND_DIST", "")
if _dist and os.path.isdir(_dist):
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")
