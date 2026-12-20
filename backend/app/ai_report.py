"""Generate laporan naratif EDOM dari payload analisis (AI opsional + fallback lokal).

Konfigurasi env:
- GEMINI_API_KEY            -> memakai Google Gemini REST API
- OPENAI_API_KEY / AI_API_KEY -> memakai endpoint OpenAI-compatible chat/completions
- AI_MODEL                  -> override nama model
- AI_BASE_URL               -> override base URL OpenAI-compatible (mis. OpenRouter/Groq/lokal)

Tanpa API key, laporan tetap dibuat secara lokal dari angka agregat (tanpa memanggil layanan luar).
"""
import json
import os
import urllib.error
import urllib.request


def ai_status(api_key=None):
    kunci_browser = (api_key or "").strip()
    if kunci_browser:
        return {
            "available": True,
            "provider": "gemini",
            "model": os.environ.get("AI_MODEL") or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash",
            "source": "browser",
        }
    if os.environ.get("GEMINI_API_KEY"):
        return {
            "available": True,
            "provider": "gemini",
            "model": os.environ.get("AI_MODEL") or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash",
        }
    if os.environ.get("OPENAI_API_KEY") or os.environ.get("AI_API_KEY"):
        return {
            "available": True,
            "provider": "openai",
            "model": os.environ.get("AI_MODEL") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini",
            "base_url": (os.environ.get("AI_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
        }
    return {"available": False, "provider": "lokal", "model": "template-lokal"}


def _ringkas_data(payload):
    ov = payload.get("overview") or {}
    temuan = payload.get("temuan") or {}
    topik = payload.get("topik") or {}
    semester = payload.get("semester") or {}

    def ambil(rows, keys, limit=40):
        out = []
        for r in (rows or [])[:limit]:
            out.append({k: r.get(k) for k in keys if k in r})
        return out

    return {
        "periode": semester.get("active") or "Semua semester",
        "semester_tersedia": semester.get("options") or [],
        "is_demo": payload.get("is_demo"),
        "overview": {k: ov.get(k) for k in [
            "n_raw", "n_analisis", "n_mahasiswa", "n_mata_kuliah", "n_dosen",
            "rata_rata", "ci_bawah", "ci_atas", "median", "sd",
            "persen_nilai_5", "persen_nilai_4_5", "persen_nilai_1_3"]},
        "distribusi_predikat": payload.get("distribusi_predikat") or [],
        "aspek": ambil(payload.get("aspek"), [
            "pertanyaan", "teks_pertanyaan", "n_jawaban", "rata_rata",
            "ci_bawah", "ci_atas", "predikat", "peringkat_aspek"], 20),
        "dimensi": ambil(payload.get("dimensi"), [
            "dimensi", "butir", "rata_rata", "ci_bawah", "ci_atas", "predikat"], 10),
        "aspek_banding": payload.get("aspek_banding") or {},
        "relibilitas_alpha": (payload.get("reliabilitas") or {}).get("alpha"),
        "per_mata_kuliah": ambil(payload.get("per_mk"), [
            "peringkat", "mata_kuliah", "n_isian", "n_mahasiswa", "rata_rata",
            "ci_bawah", "ci_atas", "predikat", "status_data", "aspek_terendah"], 40),
        "per_dosen": ambil(payload.get("per_dosen"), [
            "peringkat", "dosen", "jumlah_mk_diajar", "mata_kuliah_diajar",
            "n_isian", "n_mahasiswa", "rata_rata", "ci_bawah", "ci_atas",
            "predikat", "status_data", "aspek_terendah"], 60),
        "per_mk_dosen": ambil(payload.get("per_mk_dosen"), [
            "mata_kuliah", "dosen", "peringkat", "peringkat_dalam_mk",
            "n_isian", "rata_rata", "predikat", "status_data"], 80),
        "per_semester": ambil(payload.get("per_semester"), [
            "semester", "n_isian", "n_mahasiswa", "rata_rata", "predikat", "status_data"], 20),
        "komentar": {k: (payload.get("komentar") or {}).get(k) for k in [
            "dipakai", "persen_berkomentar"]},
        "temuan": {
            "komentar_dianalisis": temuan.get("komentar_dianalisis"),
            "komentar_keluhan": temuan.get("komentar_keluhan"),
            "komentar_saran": temuan.get("komentar_saran"),
            "persen_keluhan": temuan.get("persen_keluhan"),
            "persen_saran": temuan.get("persen_saran"),
            "temuan_spesifik": temuan.get("temuan_spesifik"),
            "prioritas_distribusi": temuan.get("prioritas_distribusi"),
            "tema": ambil(temuan.get("tema"), [
                "tema", "jumlah_komentar", "komentar_keluhan", "komentar_saran",
                "prioritas_tinggi", "rata_skor_isian", "persen_dari_komentar"], 15),
            "rekomendasi": ambil(temuan.get("rekomendasi"), [
                "tema", "jumlah_komentar", "prioritas_tinggi", "mk_terbanyak",
                "usulan_awal_tindak_lanjut"], 15),
        },
        "skor_rendah": {
            "jumlah": (payload.get("skor_rendah") or {}).get("jumlah"),
            "persen": (payload.get("skor_rendah") or {}).get("persen"),
            "tanpa_komentar": (payload.get("skor_rendah") or {}).get("tanpa_komentar"),
            "tak_tertangkap_jumlah": (payload.get("skor_rendah") or {}).get("tak_tertangkap_jumlah"),
        },
        "topik": {
            "status": topik.get("status"),
            "sumber": topik.get("sumber"),
            "profil": ambil(topik.get("profil"), [
                "cluster", "nama_topik", "jumlah_komentar", "persen",
                "rata_skor_isian", "kata_kunci"], 10),
        },
        "catatan_min_isian": (payload.get("config") or {}).get("min_isian"),
    }


def _prompt(data):
    return (
        "Anda adalah analis monitoring dan evaluasi pembelajaran (EDOM/Monev) perguruan tinggi. "
        "Buat laporan naratif dalam Bahasa Indonesia yang rapi dalam format Markdown berdasarkan DATA AGREGAT berikut.\n\n"
        "Aturan wajib:\n"
        "1. Jangan mengarang angka, nama, atau fakta yang tidak ada di data.\n"
        "2. Sertakan angka penting (rata-rata, CI 95%, jumlah isian, predikat) bila relevan.\n"
        "3. Jelaskan bahwa peringkat dosen dihitung dari rata-rata skor kuisioner mahasiswa (Q1-Q15), "
        "bersifat evaluasi internal, dan kelompok dengan isian sedikit (< batas min_isian) bersifat indikatif.\n"
        "4. Jangan menampilkan identitas mahasiswa (NIM/nama); data tidak memuatnya.\n"
        "5. Struktur laporan: Judul & Periode, Ringkasan Eksekutif, Temuan Utama, Analisis per Mata Kuliah, "
        "Peringkat Dosen (termasuk mata kuliah yang diajar), Keluhan dan Saran Mahasiswa, "
        "Rekomendasi Tindak Lanjut, serta Keterbatasan Data.\n"
        "6. Gunakan nada profesional, ringkas, dan siap dibaca pimpinan program studi.\n\n"
        "DATA AGREGAT (JSON):\n"
        + json.dumps(data, ensure_ascii=False, default=str)
    )


def _panggil_gemini(prompt, model, key=None):
    key = (key or "").strip() or os.environ["GEMINI_API_KEY"]
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent?key={key}")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4096},
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as resp:
        out = json.loads(resp.read().decode("utf-8"))
    parts = (((out.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("Respons Gemini kosong.")
    return text


def _panggil_openai(prompt, model, base_url):
    key = os.environ.get("OPENAI_API_KEY") or os.environ.get("AI_API_KEY")
    url = f"{base_url}/chat/completions"
    body = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": "Anda analis evaluasi pembelajaran yang akurat dan tidak mengarang data."},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST")
    with urllib.request.urlopen(req, timeout=90) as resp:
        out = json.loads(resp.read().decode("utf-8"))
    text = (((out.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    if not text:
        raise RuntimeError("Respons AI kosong.")
    return text


def _fmt(v, d=2):
    if v is None:
        return "—"
    try:
        return f"{float(v):.{d}f}"
    except (TypeError, ValueError):
        return str(v)


def laporan_lokal(payload, catatan_tambahan=None):
    """Laporan template lokal (dipakai bila API key AI belum diatur / panggilan AI gagal)."""
    ov = payload.get("overview") or {}
    sem = payload.get("semester") or {}
    periode = sem.get("active") or "Semua Semester"
    band = payload.get("aspek_banding") or {}
    temuan = payload.get("temuan") or {}
    rel = payload.get("reliabilitas") or {}
    L = [
        f"# Laporan Analisis EDOM / Monev Pembelajaran — {periode}",
        "",
        f"Disusun otomatis pada {payload.get('generated_at', '—')}"
        + (" · data demo sintetis" if payload.get("is_demo") else "") + ".",
        "",
    ]
    if catatan_tambahan:
        L += [f"> Catatan: {catatan_tambahan}", ""]

    L += ["## 1. Ringkasan Eksekutif", ""]
    L.append(
        f"Analisis mencakup **{ov.get('n_analisis', '—')} isian** dari "
        f"**{ov.get('n_mahasiswa', '—')} mahasiswa unik**, "
        f"**{ov.get('n_mata_kuliah', '—')} mata kuliah**, dan "
        f"**{ov.get('n_dosen', '—')} dosen**"
        + (f" pada periode **{periode}**." if sem.get("active") else ".")
    )
    L.append(
        f"Rata-rata skor keseluruhan **{_fmt(ov.get('rata_rata'))} dari 5** "
        f"(CI 95% bootstrap {_fmt(ov.get('ci_bawah'))}–{_fmt(ov.get('ci_atas'))}); "
        f"median {_fmt(ov.get('median'))}, SD {_fmt(ov.get('sd'))}. "
        f"Sebanyak {_fmt(ov.get('persen_nilai_5'), 1)}% jawaban bernilai 5 dan "
        f"{_fmt(ov.get('persen_nilai_1_3'), 1)}% bernilai 1–3."
    )
    if band:
        tinggi = (band.get("tertinggi") or {})
        rendah = (band.get("terendah") or {})
        L.append(
            f"Aspek tertinggi adalah **{tinggi.get('q', '—')}** "
            f"({_fmt(tinggi.get('rata_rata'))}) dan terendah **{rendah.get('q', '—')}** "
            f"({_fmt(rendah.get('rata_rata'))}); selisih {_fmt(band.get('selisih'))} poin "
            f"({'cukup jelas' if band.get('jelas') else 'belum jelas secara statistik'})."
        )
    L.append("")

    L += ["## 2. Temuan Utama", ""]
    for d in payload.get("dimensi") or []:
        L.append(
            f"- **{d.get('dimensi')}** ({d.get('butir')}): rata-rata {_fmt(d.get('rata_rata'))} "
            f"(CI {_fmt(d.get('ci_bawah'))}–{_fmt(d.get('ci_atas'))}), predikat {d.get('predikat', '—')}."
        )
    L.append(
        f"- Reliabilitas instrumen: Cronbach's Alpha **{_fmt(rel.get('alpha'), 3)}** "
        f"(n lengkap {rel.get('n_lengkap', '—')}, {rel.get('n_butir', '—')} butir)."
    )
    L.append(
        f"- Isian berskor ≤ {payload.get('skor_rendah', {}).get('batas', 3.4)}: "
        f"{payload.get('skor_rendah', {}).get('jumlah', '—')} isian "
        f"({_fmt(payload.get('skor_rendah', {}).get('persen'), 1)}%)."
    )
    L.append("")

    L += ["## 3. Analisis per Mata Kuliah", ""]
    per_mk = payload.get("per_mk") or []
    if per_mk:
        L.append("| Rank | Mata Kuliah | Isian | Rata-rata | CI 95% | Predikat | Status |")
        L.append("|---|---|---|---|---|---|---|")
        for r in per_mk[:25]:
            ci = "—" if r.get("ci_bawah") is None else f"{_fmt(r.get('ci_bawah'))}–{_fmt(r.get('ci_atas'))}"
            L.append(
                f"| {r.get('peringkat', '—')} | {r.get('mata_kuliah')} | {r.get('n_isian')} | "
                f"{_fmt(r.get('rata_rata'))} | {ci} | {r.get('predikat', '—')} | {r.get('status_data', '—')} |"
            )
        if len(per_mk) > 25:
            L.append(f"\n*Menampilkan 25 dari {len(per_mk)} mata kuliah.*")
    else:
        L.append("Tidak ada data mata kuliah.")
    L.append("")

    L += ["## 4. Peringkat Dosen (berdasarkan hasil kuisioner)", ""]
    per_dosen = payload.get("per_dosen") or []
    if per_dosen:
        L.append("Peringkat dihitung dari rata-rata skor kuisioner mahasiswa (Q1–Q15); "
                 "gunakan hanya untuk evaluasi internal, bukan penilaian kinerja menyeluruh.")
        L.append("")
        L.append("| Rank | Dosen | Mata Kuliah yang Diajar | Isian | Rata-rata | Predikat | Status |")
        L.append("|---|---|---|---|---|---|---|")
        for r in per_dosen[:30]:
            L.append(
                f"| {r.get('peringkat', '—')} | {r.get('dosen')} | {r.get('mata_kuliah_diajar') or '—'} | "
                f"{r.get('n_isian')} | {_fmt(r.get('rata_rata'))} | "
                f"{r.get('predikat', '—')} | {r.get('status_data', '—')} |"
            )
        if len(per_dosen) > 30:
            L.append(f"\n*Menampilkan 30 dari {len(per_dosen)} dosen.*")
    else:
        L.append("Tidak ada data dosen.")
    L.append("")

    L += ["## 5. Keluhan dan Saran Mahasiswa", ""]
    L.append(
        f"Komentar dianalisis: **{temuan.get('komentar_dianalisis', '—')}**; "
        f"memuat keluhan {temuan.get('komentar_keluhan', '—')} "
        f"({_fmt(temuan.get('persen_keluhan'), 1)}%) dan saran {temuan.get('komentar_saran', '—')} "
        f"({_fmt(temuan.get('persen_saran'), 1)}%)."
    )
    tema = temuan.get("tema") or []
    if tema:
        L.append("")
        for t in tema[:8]:
            L.append(
                f"- **{t.get('tema')}** — {t.get('jumlah_komentar', '—')} komentar "
                f"(keluhan {t.get('komentar_keluhan', '—')}, saran {t.get('komentar_saran', '—')}; "
                f"prioritas tinggi {t.get('prioritas_tinggi', '—')})."
            )
    L.append("")

    L += ["## 6. Rekomendasi Tindak Lanjut", ""]
    rekom = temuan.get("rekomendasi") or []
    if rekom:
        for r in rekom[:8]:
            L.append(
                f"- **{r.get('tema')}** ({r.get('jumlah_komentar', '—')} komentar): "
                f"{r.get('usulan_awal_tindak_lanjut', '—')}"
            )
    else:
        L.append("Belum ada rekomendasi otomatis dari tema komentar.")
    L.append("")

    topik = payload.get("topik") or {}
    if topik.get("status") == "ok" and topik.get("profil"):
        L += ["## 7. Ringkasan Topik Komentar", ""]
        for p in topik["profil"]:
            L.append(
                f"- **{p.get('nama_topik')}** — {p.get('jumlah_komentar', '—')} komentar "
                f"({_fmt(p.get('persen'), 1)}%), rata-rata skor {_fmt(p.get('rata_skor_isian'))}."
            )
        L.append("")

    L += [
        "## Keterbatasan Data",
        "",
        "- Kelompok dengan isian mahasiswa sedikit bersifat indikatif dan tidak diberi kisaran wajar.",
        "- Peringkat dosen bersumber dari rata-rata kuisioner sebagai bahan pembinaan internal.",
        "- Deteksi keluhan/saran berbasis aturan kata dan masih perlu diverifikasi manusia.",
        "- Hasil bersifat deskriptif dan tidak membuktikan hubungan sebab-akibat.",
    ]
    return "\n".join(L).strip() + "\n"


def generate_laporan(payload, api_key=None):
    """Kembalikan dict: status, provider, model, laporan, catatan.

    api_key opsional: kunci Gemini yang dikirim dari browser (tanpa perlu env server).
    """
    cfg = ai_status(api_key)
    data = _ringkas_data(payload)
    if not cfg["available"]:
        return {
            "status": "lokal",
            "provider": "lokal",
            "model": "template-lokal",
            "laporan": laporan_lokal(payload),
            "catatan": (
                "Laporan dibuat otomatis dari template data karena kunci AI belum aktif. "
                "Tempel API key Gemini di tab Laporan AI (atau atur env GEMINI_API_KEY di server) "
                "untuk mendapatkan laporan naratif AI."
            ),
        }

    prompt = _prompt(data)
    try:
        if cfg["provider"] == "gemini":
            laporan = _panggil_gemini(prompt, cfg["model"], api_key if cfg.get("source") == "browser" else None)
        else:
            laporan = _panggil_openai(prompt, cfg["model"], cfg["base_url"])
        return {
            "status": "ok",
            "provider": cfg["provider"],
            "model": cfg["model"],
            "laporan": laporan,
            "catatan": (
                "Laporan dihasilkan AI dari data agregat (tanpa NIM/nama mahasiswa). "
                "Periksa kembali angka dan narasinya sebelum dibagikan."
            ),
        }
    except Exception as e:  # fallback agar fitur tetap jalan
        pesan = f"Panggilan AI gagal ({type(e).__name__}: {e})."
        return {
            "status": "fallback",
            "provider": "lokal",
            "model": "template-lokal",
            "laporan": laporan_lokal(payload, catatan_tambahan=pesan),
            "catatan": pesan + " Menampilkan laporan template lokal.",
        }
