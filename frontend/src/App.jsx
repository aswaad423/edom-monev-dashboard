import { useEffect, useRef, useState } from 'react';
import { analyzeDemo, analyzeFiles, exportUrl, gantiSemester, generateLaporan, getHealth, sampleCsvUrl, tetapkanSemester } from './api';
import { Badge, CiChart, DataTable, DonutPredikat, HBars, Heatmap, RadarDimensi, Section, fmt, fmtInt } from './components';

const TABS = ['Ringkasan', 'Aspek & Dimensi', 'Per MK / Dosen / Kelas', 'Komentar & Temuan', 'Kualitas & Validasi', 'Topik Komentar', 'Laporan AI'];
const TAHUN_AJARAN = [];
for (let th = 2027; th >= 2022; th -= 1) {
  TAHUN_AJARAN.push({ value: `${th}1`, label: `${th}1 — ${th} Semester 1` });
  TAHUN_AJARAN.push({ value: `${th}2`, label: `${th}2 — ${th} Semester 2` });
}
// Tab tujuan ketika kartu Sorotan Utama diklik (urutan sama dengan kartu di buatSorotan).
const SOROTAN_TAB = ['Aspek & Dimensi', 'Aspek & Dimensi', 'Ringkasan', 'Komentar & Temuan', 'Komentar & Temuan', 'Aspek & Dimensi'];

const kelCols = (nameKey, nameLabel, withRank = true) => [
  ...(withRank ? [{ key: 'peringkat', label: 'Peringkat', render: (r) => (r.peringkat == null ? '—' : `#${r.peringkat}`) }] : []),
  { key: nameKey, label: nameLabel },
  { key: 'n_isian', label: 'Isian', render: (r) => fmtInt(r.n_isian) },
  { key: 'n_mahasiswa', label: 'Mhs unik', render: (r) => fmtInt(r.n_mahasiswa) },
  { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
  { key: 'ci_bawah', label: 'CI 95%', render: (r) => (r.ci_bawah == null ? '—' : `${fmt(r.ci_bawah)} – ${fmt(r.ci_atas)}`) },
  { key: 'median', label: 'Median', render: (r) => fmt(r.median, 1) },
  { key: 'sd', label: 'SD', render: (r) => fmt(r.sd) },
  { key: 'persen_isian_seragam', label: '% seragam', render: (r) => `${fmt(r.persen_isian_seragam, 1)}%` },
  { key: 'predikat', label: 'Predikat', badge: true },
  { key: 'status_data', label: 'Status data', badge: true },
  { key: 'aspek_terendah', label: 'Aspek terendah' },
];

export default function App() {
  const [files, setFiles] = useState([]);
  const [fileSemesters, setFileSemesters] = useState([]);
  const [opts, setOpts] = useState({ min_isian: 5, n_boot: 1000, hapus_isian_ganda: true, enable_clustering: false });
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [semesterLoading, setSemesterLoading] = useState(false);
  const [laporanAI, setLaporanAI] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [geminiKey, setGeminiKey] = useState(() => {
    try { return localStorage.getItem('edom_gemini_key') || ''; } catch { return ''; }
  });
  const [keyInput, setKeyInput] = useState('');
  const [keyPesan, setKeyPesan] = useState('');
  const [error, setError] = useState('');
  const [tab, setTab] = useState(TABS[0]);
  const [health, setHealth] = useState(null);
  const [view, setView] = useState('upload'); // 'upload' | 'hasil'
  const hasilRef = useRef(null);
  const fileRef = useRef(null);

  function keHalamanHasil() {
    setView('hasil');
    setTimeout(() => hasilRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120);
  }
  function kembaliKeUnggahan() {
    setView('upload');
    setTimeout(() => window.scrollTo({ top: 0, behavior: 'smooth' }), 60);
  }

  useEffect(() => { getHealth().then(setHealth).catch(() => {}); }, []);

  async function run(fn) {
    setLoading(true); setError('');
    try {
      const res = await fn();
      setData(res); setLaporanAI(null); setTab(TABS[0]);
      // Berpindah ke halaman hasil begitu analisis selesai.
      keHalamanHasil();
    } catch (e) {
      setData(null);
      setError(e.message || 'Analisisnya belum berhasil. Pastikan berkasnya berisi kolom NIM, Nama, MK, Dosen, Q1–Q15, dan Komentar & Saran, lalu coba lagi.');
    } finally { setLoading(false); }
  }

  async function gantiTahunAjaran(nilai) {
    if (!data) return;
    setSemesterLoading(true); setError('');
    try {
      const res = await gantiSemester(data.job_id, nilai);
      setData(res); setLaporanAI(null);
    } catch (e) {
      setError(e.message || 'Gagal memuat data semester/tahun ajaran yang dipilih.');
    } finally { setSemesterLoading(false); }
  }

  async function tetapkanTahunAjaran(nilai) {
    if (!data) return;
    setSemesterLoading(true); setError('');
    try {
      const res = await tetapkanSemester(data.job_id, nilai);
      setData(res); setLaporanAI(null);
    } catch (e) {
      setError(e.message || 'Gagal menetapkan tahun ajaran pada data.');
    } finally { setSemesterLoading(false); }
  }

  async function buatLaporanAI() {
    if (!data) return;
    setAiLoading(true); setError('');
    try {
      const res = await generateLaporan(data.job_id, geminiKey);
      setLaporanAI(res);
    } catch (e) {
      setError(e.message || 'Laporan AI belum berhasil dibuat. Coba lagi.');
    } finally { setAiLoading(false); }
  }

  function simpanKunciAI() {
    const k = keyInput.trim();
    if (!k) { setKeyPesan('Tempel API key Gemini terlebih dahulu.'); return; }
    try { localStorage.setItem('edom_gemini_key', k); } catch { /* penyimpanan browser diblokir */ }
    setGeminiKey(k); setKeyInput(''); setLaporanAI(null);
    setKeyPesan('Kunci tersimpan di browser ini — AI siap dipakai.');
  }

  function hapusKunciAI() {
    try { localStorage.removeItem('edom_gemini_key'); } catch { /* abaikan */ }
    setGeminiKey(''); setLaporanAI(null);
    setKeyPesan('Kunci dihapus dari browser ini.');
  }

  const ov = data?.overview;
  const semesterInfo = data?.semester || { options: [], active: null, has_data: false };
  const proyekNote = data?.is_demo
    ? 'Data demo sintetis (bukan data mahasiswa asli).'
    : `File: ${data?.filename} · ${data?.generated_at}`;

  // Sorotan & kesimpulan otomatis dari payload (untuk dibaca pimpinan/dosen).
  const sorotan = data ? buatSorotan(data) : null;

  const interpAlpha = (a) => a == null ? 'tidak dapat dihitung'
    : a >= 0.9 ? 'sangat tinggi — perlu dicatat kemungkinan efek halo (jawaban seragam)'
    : a >= 0.8 ? 'baik'
    : a >= 0.7 ? 'memadai'
    : a >= 0.6 ? 'cukup — sebaiknya dicermati'
    : 'rendah, instrumennya perlu ditinjau lebih lanjut';

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">ED</span>
          <div><b>EDOM Monev</b><span>Monitoring Pembelajaran</span></div>
        </div>
        <nav className="side-menu" aria-label="Menu utama">
          <div className="side-label">MENU UTAMA</div>
          <button type="button" className={`side-item${view === 'upload' ? ' active' : ''}`} onClick={kembaliKeUnggahan}>
            Beranda<span className="side-sub">Unggah berkas &amp; panduan</span>
          </button>
          <button type="button" className={`side-item${view === 'hasil' ? ' active' : ''}`} disabled={!data} onClick={keHalamanHasil}>
            Hasil Analisis<span className="side-sub">{data ? 'Buka halaman hasil' : 'Belum ada — jalankan analisis dulu'}</span>
          </button>
          <div className="side-label">RINCIAN HASIL</div>
          {TABS.map((t) => (
            <button type="button" key={t} disabled={!data}
              className={`side-item${view === 'hasil' && tab === t ? ' active' : ''}`}
              onClick={() => { setTab(t); keHalamanHasil(); }}>{t}</button>
          ))}
        </nav>
        <div className="side-foot">
          <span className="side-dot" /> API {health ? health.status : '…'}
          <span className="side-foot-sub">{health?.topik_csv_available ? 'Hasil topik tersedia (CSV notebook)' : health?.clustering_available ? 'Pengelompokan topik tersedia' : 'Pengelompokan topik: opsional, nonaktif'}</span>
        </div>
      </aside>

      <div className="main">
      <header className="topbar">
        <div className="topbar-crumb">
          <b>{view === 'upload' ? 'Beranda' : 'Hasil Analisis'}</b>
          <span>{view === 'upload' ? 'Unggah & panduan' : tab}</span>
        </div>
        <div className="topbar-pills">
          <span className={`pill ${health?.status === 'ok' ? 'pill-live' : 'pill-off'}`}><i />{health?.status === 'ok' ? 'API Terhubung' : health ? 'API Bermasalah' : 'Menghubungkan API…'}</span>
          <span className="pill pill-mode">{!data ? 'Belum ada data' : data.is_demo ? 'Data simulasi (demo)' : 'Data asli'}</span>
        </div>
      </header>

      <header className="hero">
        <div className="hero-inner">
          <div className="hero-badge">MONITORING &amp; EVALUASI PEMBELAJARAN</div>
          <h1>Dashboard EDOM Monev Pembelajaran</h1>
          <p className="hero-sub">
            Halaman ini merangkum jawaban mahasiswa pada evaluasi pembelajaran (EDOM/Monev).
            Selain angka rata-rata tiap aspek, Anda juga bisa melihat seberapa besar ketidakpastian
            angkanya, komentar-komentar yang masuk, dan bagian mana yang sebaiknya dibaca lebih dulu
            oleh program studi. Nama dan NIM responden tidak pernah ditampilkan di sini.
          </p>
          <div className="hero-chips">
            <span className="chip">Kisaran wajar dihitung per mahasiswa</span>
            <span className="chip">Cronbach's Alpha</span>
            <span className="chip">Komentar sudah disensor</span>
            {health && (
              <span className="chip">
                API {health.status}
                {health.topik_csv_available ? ' · hasil topik dari CSV notebook' : health.clustering_available ? ' · clustering tersedia' : ' · pengelompokan topik: opsional, sedang nonaktif'}
              </span>
            )}
          </div>
          {data && ov && view === 'hasil' && (
            <div className="hero-stats">
              <div><b>{fmt(ov.rata_rata)}</b><span>rata-rata skor /5</span></div>
              <div><b>{fmtInt(ov.n_analisis)}</b><span>isian dianalisis</span></div>
              <div><b>{fmtInt(ov.n_mahasiswa)}</b><span>mahasiswa unik</span></div>
              <div><b>{fmtInt(ov.n_mata_kuliah)} MK</b><span>{fmtInt(ov.n_dosen)} dosen</span></div>
            </div>
          )}
        </div>
      </header>

      {view === 'upload' && (
      <>
      {data && (
        <div className="hasil-terakhir">
          <p>
            Hasil analisis terakhir Anda masih ada di halaman ini ({fmtInt(data.overview.n_analisis)} isian ·
            rata-rata {fmt(data.overview.rata_rata)}). Tombol di samping hanya membukanya lagi —
            tidak ada berkas yang diunggah ulang dan tidak ada perhitungan baru.
          </p>
          <button className="primary" onClick={keHalamanHasil}>Lihat Hasil Analisis Terakhir →</button>
        </div>
      )}

      <h2 className="mulai-judul">Pilih Cara Memulai</h2>
      <p className="muted mulai-intro">
        Kalau ini kunjungan pertama Anda, mulailah dari kartu kuning di tengah — isinya data contoh,
        jadi Anda bisa berkeliling dulu tanpa menyiapkan berkas. Tiga kartu di bawah ini saja yang
        perlu diperhatikan; masing-masing sudah tertulis untuk situasi yang mana.
      </p>
      <div className="pilihan-grid" aria-label="Cara memulai">
        <article className="pilihan pilihan-biru">
          <span className="pilihan-nomor">1</span>
          <h3>Unggah File Anda</h3>
          <p>Punya berkas hasil isian mahasiswa? Pakai kartu ini. Bisa pilih satu atau beberapa
            berkas sekaligus (mis. data semester 20252 dan 20261); semuanya digabung otomatis lalu
            hasilnya membuka di halaman berikutnya.</p>
          <label className="btn btn-pilih">
            <input ref={fileRef} type="file" className="sr-only" accept=".csv,.xlsx,.xls" multiple
              onChange={(e) => {
                const list = Array.from(e.target.files || []);
                setFiles(list); setFileSemesters(list.map(() => ''));
              }} />
            Pilih File (.csv / .xlsx)…
          </label>
          <span className="nama-file">
            {files.length > 0
              ? `Terpilih (${files.length}): ${files.map((f) => f.name).join(', ')}`
              : 'Belum ada berkas yang dipilih'}
          </span>
          {files.length > 0 && (
            <div className="file-semesters">
              <span className="muted small">Tahun ajaran/semester tiap berkas (opsional — isi bila berkas belum punya kolom Semester):</span>
              {files.map((f, i) => (
                <label key={`${f.name}-${i}`} className="file-semester-row">
                  <span title={f.name}>{f.name}</span>
                  <select value={fileSemesters[i] || ''}
                    onChange={(e) => {
                      const next = [...fileSemesters]; next[i] = e.target.value; setFileSemesters(next);
                    }}>
                    <option value="">— Pilih tahun ajaran —</option>
                    {TAHUN_AJARAN.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                </label>
              ))}
            </div>
          )}
          <button className="btn-aksi primary" disabled={loading || files.length === 0}
            onClick={() => run(() => analyzeFiles(files, opts, fileSemesters))}>
            {loading ? 'Menganalisis…' : files.length > 1 ? `Analisis ${files.length} File` : 'Analisis File'}
          </button>
          <span className="pilihan-hint">Boleh pilih lebih dari satu file. Isi tahun ajaran/semester per berkas bila kolom Semester belum ada (mis. 2025-2 akan disimpan sebagai 20252).</span>
        </article>

        <article className="pilihan pilihan-emas">
          {!data && <span className="badge-mulai">UNTUK PEMULA — MULAI DARI SINI</span>}
          <span className="pilihan-nomor">2</span>
          <h3>Coba Data Demo</h3>
          <p>Tidak punya berkas? Tidak masalah. Server akan menganalisis data contoh yang sengaja
            dibuat untuk latihan, lengkap dengan komentar palsunya. Semuanya bertuliskan “demo”,
            jadi tidak akan tertukar dengan data sungguhan.</p>
          <button className="btn-aksi btn-demo" disabled={loading}
            onClick={() => run(() => analyzeDemo(opts))}>Muat Data Demo</button>
          <span className="pilihan-hint">Sekali klik, Anda langsung dibawa ke halaman contoh hasilnya.</span>
        </article>

        <article className="pilihan pilihan-navy">
          <span className="pilihan-nomor">3</span>
          <h3>Pelajari Formatnya Dulu</h3>
          <p>Tombol ini hanya mengunduh satu berkas contoh ke komputer Anda untuk dilihat kolom-kolomnya.
            Tidak ada yang dianalisis dan tidak ada data yang dikirim ke mana pun.</p>
          <a className="btn btn-aksi btn-aksi-netral" href={sampleCsvUrl}>Unduh CSV Demo</a>
          <span className="pilihan-hint">Sudah terbuka? Coba unggah balik lewat kartu nomor 1 buat latihan.</span>
        </article>
      </div>

      <section className="card upload">
        <h2>Pengaturan Analisis <span className="opsional">— boleh dibiarkan, tidak wajib diubah</span></h2>
        <p className="muted small intro-text">
          Empat pengaturan ini hanya memengaruhi cara angka dihitung. Untuk percobaan pertama, biarkan
          semuanya seperti sedia kala, lalu langsung jalankan dari kartu di atas. Berkas yang diterima berisi
          kolom NIM, Nama, MK, Dosen, Q1–Q15, dan Komentar &amp; Saran (.csv/.xlsx, paling besar
          {health?.max_upload_mb ?? 10} MB per berkas; beberapa berkas boleh dipilih sekaligus untuk
          digabung, misalnya data 20252 dan 20261). Nama dan NIM responden selalu disamarkan (misalnya R001),
          dan komentar yang menyebut nama atau nomor ikut disensor.
        </p>
        <div className="opts opts-grid">
          <label>Min. isian kelompok <input type="number" min="1" value={opts.min_isian}
            onChange={(e) => setOpts({ ...opts, min_isian: Number(e.target.value) })} />
            <span className="hint">Mata kuliah atau dosen yang isian mahasiswanya kurang dari angka ini akan ditandai “indikatif” — angkanya tetap ditampilkan, tetapi jangan dijadikan dasar keputusan dulu.</span></label>
          <label>Bootstrap <select value={opts.n_boot} onChange={(e) => setOpts({ ...opts, n_boot: Number(e.target.value) })}>
            <option value={500}>500 (cepat)</option><option value={1000}>1000</option><option value={2000}>2000 (seperti notebook)</option>
          </select>
            <span className="hint">Besarnya ulangan hitung untuk kisaran wajar rata-rata (CI 95%). Angka kecil selesai lebih cepat, angka besar hasilnya lebih stabil.</span></label>
          <label><input type="checkbox" checked={opts.hapus_isian_ganda}
            onChange={(e) => setOpts({ ...opts, hapus_isian_ganda: e.target.checked })} /> Tangani isian ganda (pakai terakhir)
            <span className="hint">Kalau mahasiswa yang sama ternyata mengisi mata kuliah dan dosen yang sama dua kali, cukup isian terakhirnya saja yang dihitung.</span></label>
          <label><input type="checkbox" checked={opts.enable_clustering}
            onChange={(e) => setOpts({ ...opts, enable_clustering: e.target.checked })} /> Hitung ulang clustering MPNet+K-Means di server (berat, opsional)
            <span className="hint">Hasil topik sudah tersedia dari CSV notebook, jadi biarkan mati. Centang hanya bila ingin menghitung ulang klaster langsung dari komentar berkas ini (butuh pustaka tambahan).</span></label>
        </div>
        <p className="muted small">Sudah selesai? Naik kembali ke kartu nomor 1 atau 2 untuk menjalankannya.</p>
        {opts.enable_clustering && !health?.clustering_available && (
          <p className="warn">Pustaka clustering tambahan belum terpasang di server ini, jadi penghitungan ulang tidak bisa dijalankan. Halaman Topik Komentar tetap menampilkan hasil dari CSV notebook — analisis skor dan komentar tidak terpengaruh.</p>
        )}
        {error && <p className="error">{error}</p>}
      </section>

      <section className="card tone-soft panduan">
        <h2>Panduan untuk Pembaca Baru</h2>
        <p className="muted small">Bagian ini sengaja ditulis tanpa istilah berat. Klik judulnya untuk membuka penjelasan yang Anda butuhkan.</p>

        <details open>
          <summary>Bingung memilih tombol? Perbandingan keempat tombol utama</summary>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Tombol</th><th>Apa yang terjadi saat diklik</th><th>Kapan dipakai</th></tr></thead>
              <tbody>
                <tr>
                  <td><b>Analisis File</b><br /><span className="muted small">(di kartu nomor 1)</span></td>
                  <td>Berkas pilihan Anda dikirim ke server, dihitung, lalu halaman hasilnya terbuka. Selama belum ada berkas yang dipilih, tombol ini masih nonaktif — jadi jangan heran kalau diklik tidak terjadi apa-apa.</td>
                  <td>Anda sudah memegang berkas Monev yang asli dan ingin membaca hasilnya.</td>
                </tr>
                <tr>
                  <td><b>Muat Data Demo</b><br /><span className="muted small">(di kartu nomor 2)</span></td>
                  <td>Tidak ada berkas dari Anda yang dikirim. Server menjalankan analisisnya sendiri pada data contoh, jadi Anda bisa melihat seluruh halaman hasil tanpa menyiapkan apa pun. Di setiap sudut tertulis “demo” supaya tidak tertukar dengan data sungguhan.</td>
                  <td>Kunjungan pertama, latihan sebelum memakai data asli, atau menyiapkan bahan presentasi.</td>
                </tr>
                <tr>
                  <td><b>Unduh CSV Demo</b><br /><span className="muted small">(di kartu nomor 3)</span></td>
                  <td>Sekadar mengunduh satu berkas contoh ke komputer Anda. Tidak ada perhitungan yang berjalan.</td>
                  <td>Saat Anda ingin memastikan berkas Anda nanti bentuknya seperti apa.</td>
                </tr>
                <tr>
                  <td><b>Lihat Hasil Analisis Terakhir</b><br /><span className="muted small">(pita di atas kartu, bila ada)</span></td>
                  <td>Tidak menghitung ulang dan tidak mengunggah apa pun. Tombol ini hanya memindahkan Anda kembali ke halaman hasil yang tadi sudah dibuat pada sesi membuka halaman ini.</td>
                  <td>Anda sudah pernah menjalankan analisis, sempat kembali ke sini, lalu ingin melihat hasilnya lagi.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </details>

        <details>
          <summary>Cara menggunakan dasbor ini (3 langkah)</summary>
          <ol>
            <li>Pilih satu dari tiga kartu di atas. Sudah punya berkas? Pakai kartu nomor 1. Belum punya atau ingin menengok dulu? Kartu nomor 2 paling aman.</li>
            <li>Jalankan analisisnya dari tombol pada kartu yang dipilih, lalu tunggu sebentar. Di baliknya dasbor membaca semua jawaban, menghitung skor dan predikatnya, lalu menandai komentar yang berbunyi keluhan atau saran.</li>
            <li>Begitu selesai, halaman hasil terbuka sendiri. Mulailah dari tab Ringkasan — Sorotan Utamanya merangkum hal-hal yang paling penting, disusul Kesimpulan &amp; Rekomendasi. Tab lain masuk lebih dalam: per aspek, per mata kuliah/dosen/kelas, sampai komentar per komentar. Kalau ingin kembali mengunggah berkas lain, tombol “← Kembali ke Unggahan” ada di bagian atas halaman hasil.</li>
          </ol>
        </details>

        <details>
          <summary>Kolom apa saja yang dibutuhkan? (dengan contoh)</summary>
          <p>Berikut kolom-kolom yang dicari dasbor. Urutan kolomnya tidak masalah, dan nama kolom Q boleh huruf kecil (q1, q2, …).</p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>NIM</th><th>Nama</th><th>MK</th><th>Dosen</th><th>Q1 s.d. Q15</th><th>Komentar &amp; Saran</th></tr></thead>
              <tbody><tr>
                <td>20250001</td><td>Mahasiswa Uji</td><td>Struktur Data</td><td>Dr. Contoh, M.T.</td>
                <td>5, 4, 5, 4, … (angka 1–5)</td><td>“Penjelasan materinya jelas dan mudah diikuti.”</td>
              </tr></tbody>
            </table>
          </div>
          <p className="muted small">Kolom Rata-rata dan Predikat dari formulir asalnya boleh disertakan atau tidak — keduanya dihitung ulang dari jawaban Q1–Q15, jadi hasilnya selalu konsisten. Q16 (kepuasan umum) dan Semester juga boleh tidak ada; bagiannya hanya dilewati.</p>
        </details>

        <details>
          <summary>Istilah-istilah, dijelaskan sederhana</summary>
          <dl className="glosarium">
            <dt>Rata-rata skor &amp; Predikat</dt>
            <dd>Mahasiswa menjawab lima belas pertanyaan dengan nilai 1 sampai 5. Rata-rata kelima belas nilai itu menjadi skor mahasiswa tersebut: di atas 4,20 tergolong Sangat Baik, di atas 3,40 Baik, lalu Cukup Baik, Kurang Baik, dan Tidak Baik.</dd>
            <dt>CI 95% (kisaran wajar)</dt>
            <dd>Bayangkan rata-rata sebenarnya berada di suatu tempat dalam rentang ini. Kalau rentang dua kelompok sama sekali tidak bersentuhan, perbedaannya cenderung nyata. Kalau masih saling tumpang tindih, lebih aman dianggap belum berbeda.</dd>
            <dt>Cronbach's Alpha</dt>
            <dd>Alpha menunjukkan apakah kelima belas butir cenderung bergerak sejalan — responden yang memberi nilai tinggi pada satu butir umumnya juga tinggi pada butir lain. Nilai yang sangat tinggi terdengar bagus, tetapi bisa juga berarti jawaban terlalu seragam sehingga butir-butirnya tidak lagi membedakan apa pun.</dd>
            <dt>Indikatif (n &lt; batas)</dt>
            <dd>Tanda untuk kelompok yang isian mahasiswanya sedikit (bawaannya kurang dari lima). Datanya tetap ditampilkan supaya tidak ada yang disembunyikan, tetapi angka sekecil itu mudah berubah hanya karena satu-dua orang — jadi perlakukan sebagai petunjuk awal, bukan kesimpulan.</dd>
            <dt>Keluhan / Saran &amp; Prioritas Tinggi</dt>
            <dd>Sistem menandai potongan komentar yang berbunyi mengeluh atau memberi saran, lalu mengelompokkannya ke tema (misalnya jadwal, tugas, atau penyampaian materi). Label Prioritas Tinggi diberikan bila keluhan itu datang dari isian yang skornya rendah, atau muncul berulang pada mata kuliah yang sama. Potongan seperti inilah yang sebaiknya dibaca manusia sebelum ditindaklanjuti.</dd>
            <dt>Komentar tersensor</dt>
            <dd>Komentar mahasiswa kadang tidak sengaja menyebut nama sendiri, NIM, alamat email, atau nomor telepon. Bagian-bagian itu diganti tanda seperti [NAMA] atau [NOMOR] sebelum komentar ditampilkan atau dianalisis, supaya identitas orang tidak ikut tersebar.</dd>
          </dl>
        </details>
      </section>

      {!data && !loading && <p className="muted">Belum ada hasil yang ditampilkan. Pilih salah satu kartu di atas untuk memulai — kartu nomor 2 bisa langsung diklik tanpa berkas apa pun.</p>}
      </>
      )}

      {view === 'hasil' && data && ov && (
        <div className="hasil-wrap" ref={hasilRef} id="hasil">
          <div className="header-hasil">
            <button className="btn-back" onClick={kembaliKeUnggahan}>← Kembali ke Unggahan</button>
            <div>
              <h2 className="judul-hasil">Hasil Analisis {semesterInfo.active ? `— Semester ${semesterInfo.active}` : 'Keseluruhan'}</h2>
              <p className="muted small" style={{ margin: 0 }}>{proyekNote} Tekan tombol unduh di bawah ini sebelum sekitar satu jam berlalu — setelah itu hasil ini kedaluwarsa dan Anda perlu menjalankan analisisnya lagi.</p>
            </div>
          </div>
          <div className="semester-bar">
            <div>
              <label htmlFor="pilih-semester"><b>Tahun Ajaran / Semester</b></label>
              <p className="muted small" style={{ margin: '2px 0 0' }}>
                Pilih semester untuk menampilkan hasil analisis khusus periode tersebut (mis. 20261, 20252).
              </p>
            </div>
            <div className="semester-kontrol">
              {semesterInfo.options.length === 0 ? (
                <select id="pilih-semester" value="" disabled={semesterLoading}
                  title="Pilih tahun ajaran untuk menandai data ini"
                  onChange={(e) => tetapkanTahunAjaran(e.target.value)}>
                  <option value="">Pilih tahun ajaran…</option>
                  {TAHUN_AJARAN.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              ) : (
                <select id="pilih-semester" value={semesterInfo.active || ''} disabled={semesterLoading}
                  onChange={(e) => gantiTahunAjaran(e.target.value)}>
                  <option value="">Semua Semester</option>
                  {semesterInfo.options.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              )}
              {semesterLoading && <span className="muted small">Menghitung ulang…</span>}
              {semesterInfo.active && <Badge text={`Semester ${semesterInfo.active}`} />}
            </div>
            {semesterInfo.options.length === 0 && (
              <p className="muted small semester-kosong">
                Berkas ini belum memuat kolom Semester/Tahun Ajaran. Pilih tahun ajaran pada dropdown di atas
                untuk menandai data ini (mis. 20252 untuk 2025-2), lalu hasil akan dihitung ulang dengan semester tersebut.
              </p>
            )}
            {error && <p className="error">{error}</p>}
          </div>
          <div className="actions">
            <a className="btn primary" href={exportUrl(data.job_id, 'excel')}>Unduh Excel (laporan_EDOM.xlsx)</a>
            <a className="btn" href={exportUrl(data.job_id, 'ringkasan')}>Unduh Ringkasan Akhir (.txt)</a>
            <a className="btn" href={exportUrl(data.job_id, 'csv', 'hasil_per_aspek')}>CSV per aspek</a>
            <a className="btn" href={exportUrl(data.job_id, 'csv', 'saran_keluhan_tema')}>CSV tema</a>
            <a className="btn" href={exportUrl(data.job_id, 'laporan-ai-pdf')}>Laporan AI (PDF)</a>
            <button onClick={() => window.print()}>Cetak Laporan</button>
          </div>

          <nav className="tabs">
            {TABS.map((t) => <button key={t} className={tab === t ? 'tab active' : 'tab'} onClick={() => setTab(t)}>{t}</button>)}
          </nav>

          {tab === 'Ringkasan' && (
            <>
              <div className="kpis">
                <KpiBox label="Isian analisis" value={fmtInt(ov.n_analisis)} sub={`dari ${fmtInt(ov.n_raw)} baris mentah`} />
                <KpiBox label="Mahasiswa unik" value={fmtInt(ov.n_mahasiswa)} sub={`median ${fmt(ov.per_mahasiswa?.median, 1)} isian/orang`} />
                <KpiBox label="Rata-rata skor" value={fmt(ov.rata_rata)} sub={`CI 95%: ${fmt(ov.ci_bawah)} – ${fmt(ov.ci_atas)}`} />
                <KpiBox label="Median / SD" value={`${fmt(ov.median, 1)} / ${fmt(ov.sd)}`} sub={`${fmtInt(ov.n_jawaban)} jawaban`} />
                <KpiBox label="Nilai 5 / 4–5 / 1–3" value={`${fmt(ov.persen_nilai_5, 1)}%`} sub={`${fmt(ov.persen_nilai_4_5, 1)}% · ${fmt(ov.persen_nilai_1_3, 1)}%`} />
                <KpiBox label="Cronbach's Alpha" value={fmt(data.reliabilitas.alpha, 3)} sub={`n lengkap ${fmtInt(data.reliabilitas.n_lengkap)}`} />
                <KpiBox label="MK / Dosen" value={`${fmtInt(ov.n_mata_kuliah)} / ${fmtInt(ov.n_dosen)}`} sub="nama terseragamkan" />
                <KpiBox label="Komentar dipakai" value={fmtInt(data.komentar.dipakai)} sub={`${fmt(data.komentar.persen_berkomentar, 1)}% isian berkomentar`} />
              </div>

              {sorotan && (
                <Section tone="soft" title="Sorotan utama" note="Hal-hal yang paling menonjol dari data Anda, dirangkum otomatis. Enam kartu ini biasanya cukup untuk mendapat gambaran besar sebelum masuk ke rincian.">
                  <div className="sorotan-grid">
                    {sorotan.map((s, i) => (
                      <div className={`sorotan-card clickable ${s.tone}`} key={i} role="button" tabIndex={0}
                        title="Klik untuk membuka tab terkait"
                        onClick={() => setTab(SOROTAN_TAB[i] || TABS[0])}
                        onKeyDown={(e) => { if (e.key === 'Enter') setTab(SOROTAN_TAB[i] || TABS[0]); }}>
                        <div className="sorotan-label">{s.label}</div>
                        <div className="sorotan-value">{s.value}</div>
                        <div className="sorotan-sub">{s.sub}</div>
                        <div className="sorotan-cta">Lihat rinciannya →</div>
                      </div>
                    ))}
                  </div>
                </Section>
              )}

              <Section tone="blue" title="Distribusi nilai & predikat" note="Skor resmi adalah rata-rata jawaban Q1–Q15. Q16 tentang kepuasan umum, bila ada di berkas Anda, dihitung tersendiri dan tidak mengubah skor resmi.">
                <div className="grid2">
                  <div>
                    <h3>Seluruh jawaban</h3>
                    <div className="vbarchart">
                      {data.distribusi_nilai.map((r) => (
                        <div className="vbar-col" key={r.nilai}>
                          <div className="vbar-val">{fmtInt(r.jumlah)}</div>
                          <div className="vbar" style={{ height: `${Math.max(4, (r.persen / Math.max(...data.distribusi_nilai.map((x) => x.persen), 1)) * 120)}px` }} />
                          <div className="vbar-lab">{r.nilai}<br /><span className="muted small">{fmt(r.persen, 1)}%</span></div>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h3>Predikat per isian</h3>
                    <DonutPredikat rows={data.distribusi_predikat} />
                    <p className="muted small">Sangat Baik &gt;4,20 · Baik &gt;3,40 · Cukup Baik &gt;2,60 · Kurang Baik &gt;1,80.</p>
                  </div>
                </div>
              </Section>

              <Section tone="warm" title="Aspek terendah vs tertinggi" note="Perbedaan antara aspek tertinggi dan terendah hanya dianggap meyakinkan bila kisaran wajar selisihnya tidak melewati nol.">
                <p>
                  Tertinggi <b>{data.aspek_banding.tertinggi.q}</b> ({fmt(data.aspek_banding.tertinggi.rata_rata)}) vs terendah{' '}
                  <b>{data.aspek_banding.terendah.q}</b> ({fmt(data.aspek_banding.terendah.rata_rata)}): selisih{' '}
                  {fmt(data.aspek_banding.selisih)} (CI {fmt(data.aspek_banding.ci_bawah)} – {fmt(data.aspek_banding.ci_atas)}) →{' '}
                  <b>{data.aspek_banding.jelas ? 'cukup jelas (CI tidak memuat 0)' : 'belum jelas'}</b>.
                </p>
                <p className="muted">Terendah: {data.aspek_banding.tiga_terendah.join('; ')}<br />Tertinggi: {data.aspek_banding.tiga_tertinggi.join('; ')}</p>
              </Section>

              <Section tone="soft" title="Kualitas data ringkas">
                <div className="kpis">
                  <KpiBox label="Isian seragam (asal-asalan)" value={fmtInt(data.kualitas.asal_asalan)} sub={`${fmt(data.kualitas.asal_asalan_persen, 1)}% · semua-5: ${fmtInt(data.kualitas.semua_lima)}`} />
                  <KpiBox label="Isian ganda dibuang" value={fmtInt(data.kualitas.ganda_lama)} sub={`kelompok ganda: ${fmtInt(data.kualitas.isian_ganda_kelompok)}`} />
                  <KpiBox label="Skor ≤ 3,40" value={fmtInt(data.skor_rendah.jumlah)} sub={`${fmt(data.skor_rendah.persen, 1)}% isian`} />
                  <KpiBox label="Tanpa komentar (skor rendah)" value={fmtInt(data.skor_rendah.tanpa_komentar)} sub={`tak terdeteksi aturan: ${fmtInt(data.skor_rendah.tak_tertangkap_jumlah)}`} />
                </div>
                <DataTable columns={[
                  { key: 'skenario', label: 'Skenario' }, { key: 'n_isian', label: 'n isian' },
                  { key: 'rata_rata_skor', label: 'Rata-rata', render: (r) => fmt(r.rata_rata_skor, 3) }]}
                  rows={data.kualitas.sensitivitas} caption="Analisis sensitivitas: dampak membuang isian bermasalah." />
              </Section>

              {sorotan && (
                <Section tone="warm" title="Kesimpulan & rekomendasi awal"
                  note="Kalimat-kalimat di bawah ini disusun dari angka-angka di halaman ini — silakan periksa kembali ke tabel-tabel sebelum menjadikannya dasar keputusan. Usulan tindak lanjutnya masih level awal dan perlu diverifikasi program studi.">
                  <div className="kesimpulan">
                    <ol>
                      {sorotan.kesimpulan.map((k, i) => <li key={i}>{k}</li>)}
                    </ol>
                    {data.temuan.rekomendasi?.length > 0 && (
                      <>
                        <h3>Usulan tindak lanjut berdasarkan tema</h3>
                        <ul>
                          {data.temuan.rekomendasi.slice(0, 3).map((r, i) => (
                            <li key={i}><b>{r.tema}</b> ({fmtInt(r.jumlah_komentar)} komentar): {r.usulan_awal_tindak_lanjut}</li>
                          ))}
                        </ul>
                      </>
                    )}
                  </div>
                </Section>
              )}
            </>
          )}

          {tab === 'Aspek & Dimensi' && (
            <>
              <Section title="Rata-rata per aspek (Q1–Q15)" note="Redaksi tiap butir mengikuti bunyi pertanyaan pada formulir evaluasi aslinya.">
                <CiChart rows={data.aspek} getLabel={(r) => `${r.pertanyaan}. ${r.teks_pertanyaan}`}
                  getMean={(r) => r.rata_rata} getLo={(r) => r.ci_bawah} getHi={(r) => r.ci_atas} />
              </Section>
              <Section title="Tabel per aspek">
                <DataTable searchKeys={['pertanyaan', 'teks_pertanyaan']} rows={data.aspek} columns={[
                  { key: 'pertanyaan', label: 'Butir' }, { key: 'teks_pertanyaan', label: 'Pertanyaan' },
                  { key: 'n_jawaban', label: 'n' }, { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
                  { key: 'ci_bawah', label: 'CI 95%', render: (r) => `${fmt(r.ci_bawah)} – ${fmt(r.ci_atas)}` },
                  { key: 'median', label: 'Median', render: (r) => fmt(r.median, 1) },
                  { key: 'sd', label: 'SD', render: (r) => fmt(r.sd) },
                  { key: 'persen_nilai_5', label: '% nilai 5', render: (r) => fmt(r.persen_nilai_5, 1) },
                  { key: 'predikat', label: 'Predikat', badge: true },
                  { key: 'peringkat_aspek', label: 'Peringkat' }]} />
              </Section>
              <Section title="Per dimensi (pengelompokan usulan)" note="Kelima dimensi ini adalah pengelompokan awal dari notebook analisis. Bila program studi memakai pengelompokan yang berbeda, angka per butirnya tetap bisa dibaca satu per satu di tabel di atasnya.">
                <DataTable rows={data.dimensi} columns={[
                  { key: 'dimensi', label: 'Dimensi' }, { key: 'butir', label: 'Butir' },
                  { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
                  { key: 'ci_bawah', label: 'CI 95%', render: (r) => `${fmt(r.ci_bawah)} – ${fmt(r.ci_atas)}` },
                  { key: 'predikat', label: 'Predikat', badge: true }]} />
              </Section>
              <Section tone="warm" title="Profil dimensi (radar)" note="Semakin bentuknya melebar ke luar, semakin tinggi rata-rata dimensi tersebut. Perhatikan sumbunya: skala gambar ini mulai dari 3,0, bukan dari 0.">
                <RadarDimensi rows={data.dimensi} />
              </Section>
              <Section tone="soft" title="Heatmap aspek per mata kuliah"
                note="Baris adalah mata kuliah, kolomnya aspek Q1–Q15. Sel yang berwarna emas adalah titik yang paling layak ditanyakan pertama kali pada mata kuliah bersangkutan.">
                <Heatmap data={data.heatmap} />
              </Section>
              <Section title="Reliabilitas instrumen">
                <p>Cronbach's Alpha: <b>{fmt(data.reliabilitas.alpha, 3)}</b> (n lengkap {fmtInt(data.reliabilitas.n_lengkap)}, {data.reliabilitas.n_butir} butir) — interpretasi: <b>{interpAlpha(data.reliabilitas.alpha)}</b>.
                  Alpha sangat tinggi dapat menandakan jawaban seragam (efek halo), bukan berarti butir mengukur hal berbeda.</p>
                {data.reliabilitas.q16
                  ? <p>Kepuasan umum {data.reliabilitas.q16.q}: rata-rata {fmt(data.reliabilitas.q16.rata_rata)}, korelasi Spearman dengan skor {fmt(data.reliabilitas.q16.korelasi_spearman_dengan_skor, 3)} (n={fmtInt(data.reliabilitas.q16.n)}).</p>
                  : <p className="muted">Berkas ini tidak memuat Q16, jadi bagian kepuasan umum dilewati — skor resminya tetap rata-rata Q1–Q15.</p>}
                <DataTable rows={data.reliabilitas.korelasi_butir_total} columns={[
                  { key: 'pertanyaan', label: 'Butir' },
                  { key: 'korelasi_butir_total', label: 'Korelasi butir-total', render: (r) => fmt(r.korelasi_butir_total, 3) }]} />
              </Section>
            </>
          )}

          {tab === 'Per MK / Dosen / Kelas' && (
            <>
              <p className="muted small">Kelompok yang isian mahasiswanya kurang dari {data.config.min_isian} orang selalu ditandai “Indikatif” dan tidak diberi kisaran wajar, karena angkanya terlalu mudah berubah. Peringkat dihitung dari rata-rata skor kuisioner (Q1–Q15) tertinggi; tetap gunakan sebagai bahan evaluasi internal, bukan penilaian kinerja menyeluruh.</p>
              <Section tone="warm" title="Peringkat dosen berdasarkan hasil kuisioner"
                note="Urut dari rata-rata skor kuisioner tertinggi. Dosen dengan isian sedikit (< batas min. isian) ditandai Indikatif sehingga peringkatnya perlu dibaca hati-hati.">
                <DataTable rows={[...data.per_dosen].sort((a, b) => (a.peringkat ?? 9999) - (b.peringkat ?? 9999))}
                  searchKeys={['dosen']}
                  columns={[
                    { key: 'peringkat', label: 'Rank', render: (r) => (r.peringkat == null ? '—' : `#${r.peringkat}`) },
                    { key: 'dosen', label: 'Dosen' },
                    { key: 'mata_kuliah_diajar', label: 'Mata kuliah yang diajar', render: (r) => r.mata_kuliah_diajar || '—' },
                    { key: 'jumlah_mk_diajar', label: 'Jml MK', render: (r) => fmtInt(r.jumlah_mk_diajar) },
                    { key: 'n_isian', label: 'Isian', render: (r) => fmtInt(r.n_isian) },
                    { key: 'n_mahasiswa', label: 'Mhs unik', render: (r) => fmtInt(r.n_mahasiswa) },
                    { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
                    { key: 'ci_bawah', label: 'CI 95%', render: (r) => (r.ci_bawah == null ? '—' : `${fmt(r.ci_bawah)} – ${fmt(r.ci_atas)}`) },
                    { key: 'predikat', label: 'Predikat', badge: true },
                    { key: 'status_data', label: 'Status data', badge: true },
                  ]}
                  caption="Hanya untuk evaluasi internal; peringkat bersumber dari hasil kuisioner mahasiswa." />
              </Section>
              <Section title="Perbandingan rata-rata antar mata kuliah (dengan CI 95%)"
                note="Kelompok yang datanya cukup saja yang digambarkan lengkap dengan garis kisaran wajarnya. Pakai grafik ini untuk melihat mata kuliah mana yang kisarannya sudah jelas berada di bawah garis Sangat Baik (4,20).">
                <CiChart rows={data.per_mk.filter((r) => r.rata_rata != null)}
                  getLabel={(r) => `${r.mata_kuliah} (n=${r.n_isian})`}
                  getMean={(r) => r.rata_rata} getLo={(r) => r.ci_bawah} getHi={(r) => r.ci_atas} highlight={3} />
              </Section>
              <Section title="Per mata kuliah (peringkat dari hasil kuisioner)">
                <DataTable rows={data.per_mk} searchKeys={['mata_kuliah']} columns={kelCols('mata_kuliah', 'Mata kuliah')} />
              </Section>
              <Section title="Rincian per mata kuliah — dosen pengampu"
                note="Pilih mata kuliah untuk melihat daftar dosen pengampunya beserta peringkat berdasarkan rata-rata skor kuisioner pada mata kuliah tersebut.">
                <PerMkDosen rows={data.per_mk_dosen || []} mkList={data.per_mk.map((r) => r.mata_kuliah)} />
              </Section>
              <Section title="Per dosen (tabel lengkap)" note="Mata kuliah yang diajar tiap dosen sudah digabung dalam satu baris; gunakan pencarian untuk menyaring nama dosen atau mata kuliah.">
                <DataTable rows={data.per_dosen} searchKeys={['dosen', 'mata_kuliah_diajar']}
                  columns={[
                    ...kelCols('dosen', 'Dosen').slice(0, 2),
                    { key: 'jumlah_mk_diajar', label: 'Jml MK', render: (r) => fmtInt(r.jumlah_mk_diajar) },
                    { key: 'mata_kuliah_diajar', label: 'Mata kuliah yang diajar', render: (r) => r.mata_kuliah_diajar || '—' },
                    ...kelCols('dosen', 'Dosen').slice(2),
                  ]}
                  caption="Peringkat berdasarkan rata-rata skor kuisioner; hanya untuk evaluasi internal." />
              </Section>
              <Section title="Per kelas (MK × dosen)">
                <DataTable rows={data.per_kelas} searchKeys={['kelas']} columns={kelCols('kelas', 'Kelas')} />
              </Section>
              {data.per_semester && (
                <Section title="Per semester">
                  <DataTable rows={data.per_semester} searchKeys={['semester']} columns={kelCols('semester', 'Semester', false)} />
                </Section>
              )}
            </>
          )}

          {tab === 'Komentar & Temuan' && (
            <>
              <div className="kpis">
                <KpiBox label="Komentar dianalisis" value={fmtInt(data.temuan.komentar_dianalisis)} sub={`klausa: ${fmtInt(data.temuan.klausa_dianalisis)}`} />
                <KpiBox label="Memuat keluhan" value={fmtInt(data.temuan.komentar_keluhan)} sub={`${fmt(data.temuan.persen_keluhan, 1)}%`} />
                <KpiBox label="Memuat saran" value={fmtInt(data.temuan.komentar_saran)} sub={`${fmt(data.temuan.persen_saran, 1)}%`} />
                <KpiBox label="Temuan spesifik" value={fmtInt(data.temuan.temuan_spesifik)} sub={`pertahankan: ${fmtInt(data.temuan.pertahankan)}`} />
              </div>
              <Section tone="slate" title="Tema keluhan & saran" note="Penandaannya memakai aturan kata dan frasa, bukan penilaian perasaan otomatis. Satu komentar bisa sekaligus berisi keluhan dan saran, jadi jumlah keduanya tidak harus sama dengan jumlah komentar.">
                {data.temuan.tema.length > 0 ? (
                  <TemaChart rows={data.temuan.tema} />
                ) : <p className="muted">Tidak ada komentar yang tertandai sebagai keluhan atau saran.</p>}
                <DataTable rows={data.temuan.tema} columns={[
                  { key: 'tema', label: 'Tema' }, { key: 'jumlah_komentar', label: 'Komentar' },
                  { key: 'komentar_keluhan', label: 'Keluhan' }, { key: 'komentar_saran', label: 'Saran' },
                  { key: 'prioritas_tinggi', label: 'Prioritas tinggi' },
                  { key: 'rata_skor_isian', label: 'Rata skor isian', render: (r) => fmt(r.rata_skor_isian) },
                  { key: 'persen_dari_komentar', label: '% komentar', render: (r) => `${fmt(r.persen_dari_komentar, 1)}%` }]} />
              </Section>
              <Section tone="slate" title="Prioritas tinggi — untuk dibaca manual" note="Bagian ini sengaja hanya menampilkan kode dosen (Dosen-001, Dosen-002, …) dan kutipan yang sudah disensor identitasnya — cukup untuk ditindaklanjuti tanpa membuka siapa orangnya.">
                {data.temuan.prioritas_tinggi.map((r, i) => (
                  <div className="finding" key={i}>
                    <div className="finding-head"><Badge text={r.jenis} /><b>{r.tema}</b>
                      <span className="muted">{r.mata_kuliah} · {r.dosen_anonim} · skor {fmt(r.rata_rata)} · serupa di MK ini: {fmtInt(r.n_isian_serupa_mk)} isian</span></div>
                    <p>“{r.segmen}”</p>
                  </div>
                ))}
                {data.temuan.prioritas_tinggi.length === 0 && <p className="muted">Tidak ditemukan potongan komentar berprioritas tinggi. Bagus — tidak ada yang menuntut perhatian segera di daftar ini.</p>}
              </Section>
              <Section title="Rekomendasi tindak lanjut awal (perlu verifikasi prodi)">
                <DataTable rows={data.temuan.rekomendasi} searchKeys={['tema']} columns={[
                  { key: 'tema', label: 'Tema' }, { key: 'jumlah_komentar', label: 'Komentar' },
                  { key: 'prioritas_tinggi', label: 'Prioritas tinggi' }, { key: 'mk_terbanyak', label: 'MK terbanyak' },
                  { key: 'usulan_awal_tindak_lanjut', label: 'Usulan tindak lanjut' },
                  { key: 'status_validasi_prodi', label: 'Status' }]} />
              </Section>
              <Section tone="blue" title="Kata teratas dalam komentar" note="Daftar ini hanya menunjukkan kata yang paling sering muncul dan yang paling khas dibanding komentar lain. Sering muncul bukan berarti positif atau negatif — kata “tidak” dan “kurang” justru sengaja dipertahankan karena mengubah makna.">
                <div className="grid2">
                  <div><h3>Frekuensi</h3>
                    <HBars rows={data.komentar.kata_top_frekuensi} getLabel={(r) => r.kata} getValue={(r) => r.frekuensi} color="#1d4ed8" /></div>
                  <div><h3>Rata-rata TF-IDF</h3>
                    <DataTable rows={data.komentar.kata_top_tfidf.slice(0, 10)} columns={[
                      { key: 'kata', label: 'Kata' }, { key: 'rata_tfidf', label: 'Rata TF-IDF', render: (r) => fmt(r.rata_tfidf, 4) },
                      { key: 'frekuensi', label: 'Frekuensi' }]} /></div>
                </div>
              </Section>
              <Section title={`Isian berskor ≤ ${fmt(data.skor_rendah.batas)} — dibaca manual`} note={`Dari isian berskor rendah ini, ${fmtInt(data.skor_rendah.tanpa_komentar)} tidak menulis komentar sama sekali. Ada pula ${fmtInt(data.skor_rendah.tak_tertangkap_jumlah)} isian yang berkomentar tetapi tidak tertandai sebagai keluhan maupun saran oleh sistem — justru yang seperti inilah yang paling perlu dibaca manusia.`}>
                <DataTable rows={data.skor_rendah.rows} searchKeys={['mata_kuliah', 'dosen']} columns={[
                  { key: 'id_anonim', label: 'ID' }, { key: 'mata_kuliah', label: 'MK' }, { key: 'dosen', label: 'Dosen' },
                  { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
                  { key: 'predikat', label: 'Predikat', badge: true },
                  { key: 'butir_bernilai_rendah', label: 'Butir ≤2' },
                  { key: 'komentar_tersensor', label: 'Komentar (tersensor)', render: (r) => r.komentar_tersensor || '—' }]} />
              </Section>
            </>
          )}

          {tab === 'Kualitas & Validasi' && (
            <>
              <Section title="Kualitas data mentah">
                <p>Nilai tidak valid (bukan 1–5): <b>{fmtInt(data.dataset.nilai_tidak_valid)}</b> · nilai kosong: <b>{fmtInt(data.dataset.nilai_kosong_total)}</b> ·
                  baris duplikat penuh: <b>{fmtInt(data.dataset.duplikat_penuh)}</b> · NIM multi-nama: <b>{fmtInt(data.dataset.nim_multi_nama)}</b></p>
                {data.dataset.beda_rata_rata_asli != null && <p>Rata-rata asli berbeda dari hitungan ulang: {fmtInt(data.dataset.beda_rata_rata_asli)} baris; predikat berbeda: {fmtInt(data.dataset.beda_predikat_asli)} baris.</p>}
                {data.dataset.warnings_unnamed.map((w, i) => <p className="warn" key={i}>{w}</p>)}
                <DataTable rows={data.dataset.columns} searchKeys={['kolom']} columns={[
                  { key: 'kolom', label: 'Kolom' }, { key: 'terisi', label: 'Terisi' }, { key: 'kosong', label: 'Kosong' }]} />
                {data.dataset.kolom_dengan_kosong.length > 0 && (
                  <DataTable rows={data.dataset.kolom_dengan_kosong} columns={[
                    { key: 'kolom', label: 'Kolom dengan data kosong' }, { key: 'jumlah_kosong', label: 'Kosong' }]} />
                )}
              </Section>
              <Section title="Penyeragaman nama" note="Nama yang mirip tidak pernah digabung otomatis oleh sistem. Periksa daftar pasangan mirip di bawah ini dulu; penggabungan hanya dilakukan lewat koreksi yang memang sudah dipastikan.">
                <p>Dosen tidak valid: {fmtInt(data.pemetaan.dosen_tidak_valid)} isian · MK dengan ≤2 isian: {data.pemetaan.mk_kecil.map((r) => `${r.mata_kuliah} (${r.jumlah_isian})`).join(', ') || '—'}</p>
                <div className="grid2">
                  <div><h3>Pasangan MK mirip (≥0,70)</h3>
                    <DataTable rows={data.pemetaan.mk_mirip} columns={[
                      { key: 'nama_a', label: 'Nama A' }, { key: 'nama_b', label: 'Nama B' },
                      { key: 'kemiripan', label: 'Mirip', render: (r) => fmt(r.kemiripan) }]} /></div>
                  <div><h3>Pasangan dosen mirip (≥0,70)</h3>
                    <DataTable rows={data.pemetaan.dosen_mirip} columns={[
                      { key: 'nama_a', label: 'Nama A' }, { key: 'nama_b', label: 'Nama B' },
                      { key: 'kemiripan', label: 'Mirip', render: (r) => fmt(r.kemiripan) }]} /></div>
                </div>
                <DataTable rows={data.pemetaan.rows} searchKeys={['penulisan_asli', 'hasil_seragam']} columns={[
                  { key: 'jenis', label: 'Jenis' }, { key: 'penulisan_asli', label: 'Penulisan asli' },
                  { key: 'hasil_seragam', label: 'Hasil seragam', render: (r) => r.hasil_seragam ?? '—' }]} />
              </Section>
              <Section tone="warm" title="Uji kesesuaian klasifikasi otomatis" note={data.validasi.catatan}>
                <p>Sampel: {fmtInt(data.validasi.n_sampel)} ({fmtInt(data.validasi.n_terdeteksi)} terdeteksi + {fmtInt(data.validasi.n_tidak)} tidak) ·
                  sesuai {fmtInt(data.validasi.sesuai)} / tidak {fmtInt(data.validasi.tidak_sesuai)}.
                  Pelabelan manusia sesungguhnya belum dilakukan — jangan klaim akurasi terhadap penilaian manusia.</p>
                <div className="grid2">
                  <div><h3>Metrik biner (Temuan vs Bukan)</h3>
                    <DataTable rows={data.validasi.metrik} columns={[
                      { key: 'metrik', label: 'Metrik' }, { key: 'nilai', label: 'Nilai', render: (r) => fmt(r.nilai, 4) }]} /></div>
                  <div><h3>Confusion matrix [baris=pembanding, kolom=sistem]</h3>
                    {data.validasi.confusion ? (
                      <table><thead><tr><th></th><th>Bukan Temuan</th><th>Temuan</th></tr></thead>
                        <tbody>{['Bukan Temuan', 'Temuan'].map((lab, i) => (
                          <tr key={lab}><th>{lab}</th>{data.validasi.confusion[i].map((v, j) => <td key={j}>{v}</td>)}</tr>))}
                        </tbody></table>
                    ) : <p className="muted">Tidak cukup data.</p>}
                    <p className="muted small">Bila ingin validasi sungguhan oleh manusia, unduh sheet “Sampel validasi” dari Excel lalu isi kolom label manualnya.</p>
                  </div>
                </div>
              </Section>
            </>
          )}

          {tab === 'Topik Komentar' && (
            <>
              <Section title="Clustering topik komentar (MPNet + K-Means)" note="Pengelompokan ini didasarkan pada kemiripan isi komentar, bukan kategori yang tegas. Nilai silhouette yang rendah berarti batas antar kelompoknya tipis — perlakukan hasilnya sebagai bahan eksplorasi tema, bukan vonis.">
                {data.topik.status !== 'ok' ? (
                  <p className={data.topik.status === 'failed' ? 'error' : 'muted'}>
                    Status: <b>{data.topik.status}</b> — {data.topik.alasan}
                    {' '}Komentar tersedia untuk clustering: {fmtInt(data.topik.n_komentar ?? data.komentar.dipakai)}.
                  </p>
                ) : (
                  <>
                    {data.topik.sumber === 'csv_notebook' && (
                      <p className="muted small">
                        Sumber: CSV hasil notebook (topik_profil, topik_sensitivitas_k, topik_stabilitas_seed,
                        evaluasi_model) — tidak dihitung ulang dari berkas yang sedang dianalisis.
                      </p>
                    )}
                    <p>
                      Model {data.topik.model_embedding} · K={data.topik.k} · n={fmtInt(data.topik.n_komentar)} komentar ·
                      silhouette <b>{fmt(data.topik.silhouette_cosine, 3)}</b> · rata-rata ARI antar-seed{' '}
                      <b>{fmt(data.topik.ari_rata_rata, 3)}</b>
                    </p>
                    {data.topik.silhouette_cosine != null && data.topik.silhouette_cosine < 0.25 && (
                      <p className="warn">
                        {data.topik.catatan_silhouette || 'CATATAN: Silhouette di bawah 0,25. Pemisahan cluster relatif lemah dan hasil perlu ditafsirkan sebagai pengelompokan kasar.'}
                      </p>
                    )}
                    <HBars rows={data.topik.profil} getLabel={(r) => r.nama_topik} getValue={(r) => r.jumlah_komentar} color="#f5b301" />
                    <DataTable rows={data.topik.profil} columns={[
                      { key: 'cluster', label: 'Cluster' }, { key: 'nama_topik', label: 'Topik (interpretasi)' },
                      { key: 'jumlah_komentar', label: 'Komentar' }, { key: 'persen', label: '%', render: (r) => `${fmt(r.persen, 1)}%` },
                      { key: 'rata_skor_isian', label: 'Rata skor', render: (r) => fmt(r.rata_skor_isian) },
                      { key: 'persen_skor_di_bawah_sangat_baik', label: '% skor di bawah Sangat Baik', render: (r) => `${fmt(r.persen_skor_di_bawah_sangat_baik, 1)}%` },
                      { key: 'kata_kunci', label: 'Kata kunci' }]} />
                    {Object.keys(data.topik.representatif || {}).length > 0 && (
                      <p className="muted small">Tiga komentar terdekat dengan pusat setiap cluster.</p>
                    )}
                    {Object.entries(data.topik.representatif || {}).map(([c, texts]) => {
                      const nama = (data.topik.profil || []).find((p) => String(p.cluster) === String(c))?.nama_topik;
                      return (
                        <div key={c}><h3>Representatif cluster {c}{nama ? ` — ${nama}` : ''}</h3>
                          {texts.map((t, i) => <p key={i} className="finding">“{t}”</p>)}</div>
                      );
                    })}
                  </>
                )}
              </Section>
              {data.topik.status === 'ok' && (data.topik.sensitivitas_k?.length > 0 || data.topik.stabilitas_seed?.length > 0) && (
                <>
                  {data.topik.sensitivitas_k?.length > 0 && (
                    <Section title="Uji sensitivitas jumlah cluster (K)" note="Membandingkan hasil untuk beberapa jumlah cluster. K yang dipakai adalah yang ditetapkan di awal (ditandai 'ya'), bukan dipilih otomatis dari silhouette tertinggi.">
                      <DataTable rows={data.topik.sensitivitas_k} columns={[
                        { key: 'K', label: 'K' },
                        { key: 'silhouette_cosine', label: 'Silhouette cosine', render: (r) => fmt(r.silhouette_cosine, 4) },
                        { key: 'cluster_terkecil', label: 'Cluster terkecil' },
                        { key: 'cluster_terbesar', label: 'Cluster terbesar' },
                        { key: 'status', label: 'Status' },
                        { key: 'dipakai', label: 'Dipakai' }]} />
                    </Section>
                  )}
                  {data.topik.stabilitas_seed?.length > 0 && (
                    <Section title="Stabilitas antar-seed" note="ARI mendekati 1 menunjukkan pengelompokan stabil antar-seed. Rata-rata ARI ditampilkan pada ringkasan di atas.">
                      <DataTable rows={data.topik.stabilitas_seed} columns={[
                        { key: 'seed_uji', label: 'Seed uji' },
                        { key: 'ARI_terhadap_model_final', label: 'ARI terhadap model final', render: (r) => fmt(r.ARI_terhadap_model_final, 4) },
                        { key: 'silhouette_cosine', label: 'Silhouette cosine', render: (r) => fmt(r.silhouette_cosine, 4) }]} />
                    </Section>
                  )}
                </>
              )}
            </>
          )}

          {tab === 'Laporan AI' && (
            <>
              <Section tone="soft" title="Generate Laporan dengan AI"
                note="Laporan naratif disusun dari data agregat hasil analisis (tanpa NIM/nama mahasiswa). Bila API key AI belum diatur di server, laporan tetap dibuat otomatis dengan template lokal. Selalu periksa kembali angka dan narasinya sebelum dibagikan.">
                <div className="ai-status">
                  {health?.ai?.available ? (
                    <span className="badge ok">AI aktif · {health.ai.provider} · {health.ai.model}</span>
                  ) : geminiKey ? (
                    <span className="badge ok">AI aktif · Gemini · kunci tersimpan di browser ini</span>
                  ) : (
                    <span className="badge warn">Mode lokal (template data) — AI belum aktif</span>
                  )}
                </div>
                <div className="ai-key-box">
                  <label htmlFor="gemini-key"><b>Aktifkan AI Gemini</b> <span className="muted small">— tanpa ubah pengaturan server/Railway</span></label>
                  <div className="ai-key-row">
                    <input id="gemini-key" type="password" autoComplete="off" spellCheck={false}
                      placeholder={geminiKey ? 'Kunci sudah tersimpan — tempel kunci baru untuk mengganti' : 'Tempel API key Gemini di sini (AIza…)'}
                      value={keyInput} onChange={(e) => { setKeyInput(e.target.value); setKeyPesan(''); }}
                      onKeyDown={(e) => { if (e.key === 'Enter') simpanKunciAI(); }} />
                    <button className="primary" type="button" onClick={simpanKunciAI}>Aktifkan AI</button>
                    {geminiKey && <button type="button" onClick={hapusKunciAI}>Hapus kunci</button>}
                  </div>
                  {keyPesan && <p className="muted small" style={{ margin: '6px 0 0' }}>{keyPesan}</p>}
                  <p className="muted small" style={{ margin: '6px 0 0' }}>
                    Kunci hanya disimpan di browser Anda dan dikirim ke server saat laporan dibuat — tidak ditulis ke kode/repo.
                    Buat kunci gratis di <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">aistudio.google.com/apikey</a>.
                  </p>
                </div>
                <div className="actions" style={{ marginTop: 12 }}>
                  <button className="primary" disabled={aiLoading} onClick={buatLaporanAI}>
                    {aiLoading ? 'Menyusun laporan…' : laporanAI ? 'Generate Ulang Laporan' : 'Generate Laporan AI'}
                  </button>
                  <a className="btn primary" href={exportUrl(data.job_id, 'laporan-ai-pdf')}>Unduh Laporan (PDF)</a>
                  {laporanAI && (
                    <a className="btn" href={exportUrl(data.job_id, 'laporan-ai')}>Unduh Laporan (.md)</a>
                  )}
                  {laporanAI && (
                    <button onClick={() => navigator.clipboard?.writeText(laporanAI.laporan || '')}>Salin Teks</button>
                  )}
                </div>
                {error && <p className="error">{error}</p>}
                {laporanAI && (
                  <>
                    <p className="muted small">
                      Sumber: <b>{laporanAI.provider === 'lokal' ? 'template lokal' : `AI (${laporanAI.provider})`}</b>
                      {laporanAI.model ? ` · model ${laporanAI.model}` : ''}
                      {laporanAI.catatan ? ` — ${laporanAI.catatan}` : ''}
                    </p>
                    <LaporanAIView text={laporanAI.laporan} />
                  </>
                )}
                {!laporanAI && !aiLoading && (
                  <p className="muted">Belum ada laporan. Klik <b>Generate Laporan AI</b> untuk membuat ringkasan naratif dari hasil analisis di periode yang sedang dipilih.</p>
                )}
              </Section>
            </>
          )}

          <footer className="muted small">
            Catatan terakhir: peringkat dosen dihitung dari rata-rata hasil kuisioner dan hanya sebagai bahan pembinaan/evaluasi internal, bukan penilaian kinerja menyeluruh.
            Deteksi keluhan dan saran memakai aturan kata dan masih perlu dibaca manusia sebelum dipakai mengambil keputusan.
            Berkas Excel yang diunduh berisi nama dosen dan kode responden — perlakukan sebagai dokumen internal, jangan sebar sembarangan.
          </footer>
        </div>
      )}
      </div>
    </div>
  );
}

/** Kartu sorotan + kalimat kesimpulan, semuanya diturunkan dari payload analisis. */
function buatSorotan(d) {
  const ov = d.overview, band = d.aspek_banding;
  const sb = d.distribusi_predikat.find((x) => x.predikat === 'Sangat Baik');
  const temaKeluhan = [...(d.temuan.tema || [])].sort((a, b) => (b.komentar_keluhan || 0) - (a.komentar_keluhan || 0))[0];
  const prioriTinggi = (d.temuan.prioritas_distribusi || []).find((x) => x.prioritas === 'Tinggi')?.jumlah_klausa ?? 0;
  const tinggi = d.aspek.find((a) => a.pertanyaan === band.tertinggi.q);
  const rendah = d.aspek.find((a) => a.pertanyaan === band.terendah.q);
  const dimRen = [...(d.dimensi || [])].sort((a, b) => a.rata_rata - b.rata_rata)[0];
  const alpha = d.reliabilitas.alpha;
  const alphaText = alpha == null ? 'tidak dapat dihitung'
    : alpha >= 0.9 ? 'sangat tinggi — hati-hati, bisa jadi efek halo'
    : alpha >= 0.8 ? 'baik' : alpha >= 0.7 ? 'memadai' : 'perlu perhatian';
  const cards = [
    { tone: 'good', label: 'Aspek terkuat', value: `${band.tertinggi.q} · ${fmt(band.tertinggi.rata_rata)}`,
      sub: tinggi?.teks_pertanyaan || '' },
    { tone: 'warn', label: 'Aspek perlu perhatian', value: `${band.terendah.q} · ${fmt(band.terendah.rata_rata)}`,
      sub: rendah?.teks_pertanyaan || '' },
    { tone: 'good', label: 'Predikat Sangat Baik', value: `${fmt(sb?.persen ?? 0, 1)}% isian`,
      sub: `dari total rata-rata ${fmt(ov.rata_rata)} (kisaran wajar ${fmt(ov.ci_bawah)}–${fmt(ov.ci_atas)}) untuk seluruh isian` },
    { tone: 'warn', label: 'Keluhan terbanyak', value: temaKeluhan ? `${temaKeluhan.komentar_keluhan} komentar` : '—',
      sub: temaKeluhan ? temaKeluhan.tema : 'tidak ada tema keluhan terdeteksi' },
    { tone: 'bad', label: 'Perlu dibaca manual', value: `${fmtInt(prioriTinggi)} klausa`,
      sub: `${fmtInt(prioriTinggi)} potongan komentar berprioritas tinggi, ditambah ${fmtInt(d.skor_rendah.jumlah)} isian yang skornya 3,40 ke bawah` },
    { tone: 'netral', label: "Reliabilitas (Cronbach's Alpha)", value: fmt(alpha, 3),
      sub: `${alphaText} · n lengkap ${fmtInt(d.reliabilitas.n_lengkap)}` },
  ];
  const kesimpulan = [
    `Rata-rata keseluruhan ada di angka ${fmt(ov.rata_rata)} dari skala 5 (kisaran wajar ${fmt(ov.ci_bawah)}–${fmt(ov.ci_atas)}), pada kategori ${ov.rata_rata > 4.2 ? 'Sangat Baik' : ov.rata_rata > 3.4 ? 'Baik' : 'Cukup'} — dari ${fmtInt(ov.n_analisis)} isian yang dipakai dan ${fmtInt(ov.n_mahasiswa)} mahasiswa unik, ${fmt(sb?.persen ?? 0, 1)}% di antaranya masuk predikat Sangat Baik.`,
    `Butir yang paling disukai mahasiswa adalah ${band.tertinggi.q} (${fmt(band.tertinggi.rata_rata)}), sedangkan yang paling lemah ${band.terendah.q} (${fmt(band.terendah.rata_rata)}). Selisihnya ${fmt(band.selisih)} poin, dan ${band.jelas ? 'karena kisaran wajar selisihnya tidak menyentuh nol, perbedaan ini cukup bisa dipercaya' : 'karena kisaran wajar selisihnya masih menyentuh nol, perbedaan ini sebaiknya belum dianggap perbedaan yang nyata'}.`,
    dimRen ? `Di antara kelima dimensi, ${dimRen.dimensi} yang paling rendah (${fmt(dimRen.rata_rata)}). Kalau perbaikan harus dimulai dari satu tempat, dimensi inilah kandidat paling masuk akal.` : '',
    temaKeluhan ? `Komentar keluhan paling sering berkisar pada ${temaKeluhan.tema} (${fmtInt(temaKeluhan.komentar_keluhan)} komentar). Sebanyak ${fmtInt(prioriTinggi)} potongan komentar berprioritas tinggi menunggu untuk dibaca dan dipastikan dulu oleh program studi sebelum ditindaklanjuti.` : '',
    `Kekonsistenan jawaban antarbutir tergolong ${alphaText} (Alpha ${fmt(alpha, 3)}). Terakhir, ingat batas-batasnya: kelompok kecil sifatnya hanya petunjuk awal, hasil per dosen bukan peringkat kinerja, dan tanda keluhan/saran dari sistem masih perlu dibaca ulang oleh manusia.`,
  ].filter(Boolean);
  cards.kesimpulan = kesimpulan;
  return cards;
}

function inlineMarkdown(s) {
  return String(s ?? '').split(/(\*\*[^*]+\*\*)/g).map((p, i) =>
    p.startsWith('**') && p.endsWith('**') ? <strong key={i}>{p.slice(2, -2)}</strong> : p);
}

function LaporanAIView({ text }) {
  const lines = String(text || '').split(/\r?\n/);
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const trim = line.trim();
    if (!trim) { i += 1; continue; }
    if (trim.startsWith('|')) {
      const blok = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) { blok.push(lines[i].trim()); i += 1; }
      const rows = blok.map((b) => b.split('|').slice(1, -1).map((c) => c.trim()))
        .filter((r) => !r.every((c) => /^[-: ]+$/.test(c)));
      if (rows.length) {
        out.push(
          <div className="table-wrap" key={`t${out.length}`}>
            <table>
              <thead><tr>{rows[0].map((c, j) => <th key={j}>{inlineMarkdown(c)}</th>)}</tr></thead>
              <tbody>{rows.slice(1).map((r, ri) => (
                <tr key={ri}>{r.map((c, j) => <td key={j}>{inlineMarkdown(c)}</td>)}</tr>
              ))}</tbody>
            </table>
          </div>
        );
      }
      continue;
    }
    if (trim.startsWith('- ')) {
      const items = [];
      while (i < lines.length && lines[i].trim().startsWith('- ')) {
        items.push(lines[i].trim().slice(2)); i += 1;
      }
      out.push(<ul key={`u${out.length}`}>{items.map((it, j) => <li key={j}>{inlineMarkdown(it)}</li>)}</ul>);
      continue;
    }
    if (trim.startsWith('### ')) { out.push(<h4 key={`h4${out.length}`}>{inlineMarkdown(trim.slice(4))}</h4>); i += 1; continue; }
    if (trim.startsWith('## ')) { out.push(<h3 key={`h3${out.length}`}>{inlineMarkdown(trim.slice(3))}</h3>); i += 1; continue; }
    if (trim.startsWith('# ')) { out.push(<h2 key={`h2${out.length}`}>{inlineMarkdown(trim.slice(2))}</h2>); i += 1; continue; }
    if (trim.startsWith('> ')) { out.push(<blockquote key={`q${out.length}`}>{inlineMarkdown(trim.slice(2))}</blockquote>); i += 1; continue; }
    out.push(<p key={`p${out.length}`}>{inlineMarkdown(trim)}</p>); i += 1;
  }
  return <div className="ai-report">{out}</div>;
}

function PerMkDosen({ rows, mkList }) {
  const [mk, setMk] = useState('');
  const pilihan = mkList || [];
  const aktif = pilihan.includes(mk) ? mk : (pilihan[0] || '');
  if (!pilihan.length) return <p className="muted">Belum ada data mata kuliah.</p>;
  const daftar = (rows || [])
    .filter((r) => r.mata_kuliah === aktif)
    .sort((a, b) => (a.peringkat_dalam_mk ?? a.peringkat ?? 9999) - (b.peringkat_dalam_mk ?? b.peringkat ?? 9999));
  return (
    <div>
      <div className="semester-kontrol" style={{ marginBottom: 10 }}>
        <label htmlFor="pilih-mk">Mata kuliah:</label>
        <select id="pilih-mk" value={aktif} onChange={(e) => setMk(e.target.value)}>
          {pilihan.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      </div>
      <DataTable rows={daftar} columns={[
        { key: 'peringkat_dalam_mk', label: 'Rank di MK ini', render: (r) => (r.peringkat_dalam_mk == null ? '—' : `#${r.peringkat_dalam_mk}`) },
        { key: 'peringkat', label: 'Rank keseluruhan', render: (r) => (r.peringkat == null ? '—' : `#${r.peringkat}`) },
        { key: 'dosen', label: 'Dosen' },
        { key: 'n_isian', label: 'Isian', render: (r) => fmtInt(r.n_isian) },
        { key: 'n_mahasiswa', label: 'Mhs unik', render: (r) => fmtInt(r.n_mahasiswa) },
        { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
        { key: 'ci_bawah', label: 'CI 95%', render: (r) => (r.ci_bawah == null ? '—' : `${fmt(r.ci_bawah)} – ${fmt(r.ci_atas)}`) },
        { key: 'predikat', label: 'Predikat', badge: true },
        { key: 'status_data', label: 'Status data', badge: true },
        { key: 'aspek_terendah', label: 'Aspek terendah' },
      ]} />
    </div>
  );
}

function KpiBox({ label, value, sub }) {
  return <div className="kpi"><div className="kpi-label">{label}</div><div className="kpi-value">{value}</div>{sub && <div className="kpi-sub">{sub}</div>}</div>;
}

function TemaChart({ rows }) {
  const max = Math.max(...rows.map((r) => r.jumlah_komentar), 1);
  return (
    <div className="hbars">
      {rows.map((r, i) => (
        <div className="hbar-row" key={i}>
          <div className="hbar-label" title={r.tema}>{r.tema}</div>
          <div className="hbar-track stack">
            <div className="hbar-seg bad" style={{ width: `${(r.komentar_keluhan / max) * 100}%` }} />
            <div className="hbar-seg warn-blue" style={{ width: `${(r.komentar_saran / max) * 100}%` }} />
          </div>
          <div className="hbar-val">{r.komentar_keluhan} + {r.komentar_saran}</div>
        </div>
      ))}
      <p className="muted small"><span className="dot bad" /> keluhan · <span className="dot blue" /> saran (satu komentar bisa keduanya)</p>
    </div>
  );
}
