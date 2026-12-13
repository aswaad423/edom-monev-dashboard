import { useEffect, useRef, useState } from 'react';
import { analyzeDemo, analyzeFile, exportUrl, getHealth, sampleCsvUrl } from './api';
import { Badge, CiChart, DataTable, DonutPredikat, HBars, Heatmap, RadarDimensi, Section, fmt, fmtInt } from './components';

const TABS = ['Ringkasan', 'Aspek & Dimensi', 'Per MK / Dosen / Kelas', 'Komentar & Temuan', 'Kualitas & Validasi', 'Topik Komentar'];
// Tab tujuan ketika kartu Sorotan Utama diklik (urutan sama dengan kartu di buatSorotan).
const SOROTAN_TAB = ['Aspek & Dimensi', 'Aspek & Dimensi', 'Ringkasan', 'Komentar & Temuan', 'Komentar & Temuan', 'Aspek & Dimensi'];

const kelCols = (nameKey, nameLabel) => [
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
  const [file, setFile] = useState(null);
  const [opts, setOpts] = useState({ min_isian: 5, n_boot: 1000, hapus_isian_ganda: true, enable_clustering: false });
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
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
      setData(res); setTab(TABS[0]);
      // Berpindah ke halaman hasil begitu analisis selesai.
      keHalamanHasil();
    } catch (e) {
      setData(null);
      setError(e.message || 'Gagal menganalisis. Periksa format file (butuh kolom NIM/Nama/MK/Dosen/Q1..Q15/Komentar).');
    } finally { setLoading(false); }
  }

  const ov = data?.overview;
  const proyekNote = data?.is_demo
    ? 'Data demo sintetis (bukan data mahasiswa asli).'
    : `File: ${data?.filename} · ${data?.generated_at}`;

  // Sorotan & kesimpulan otomatis dari payload (untuk dibaca pimpinan/dosen).
  const sorotan = data ? buatSorotan(data) : null;

  const interpAlpha = (a) => a == null ? 'tidak dapat dihitung'
    : a >= 0.9 ? 'sangat tinggi — perlu dicatat kemungkinan efek halo (jawaban seragam)'
    : a >= 0.8 ? 'baik / tinggi'
    : a >= 0.7 ? 'memadai'
    : a >= 0.6 ? 'cukup, perlu perhatian'
    : 'rendah — instrumen perlu ditinjau';

  return (
    <div className="page">
      <header className="hero">
        <div className="hero-inner">
          <div className="hero-badge">MONITORING &amp; EVALUASI PEMBELAJARAN</div>
          <h1>Dashboard EDOM Monev Pembelajaran</h1>
          <p className="hero-sub">
            Dasbor ini menyajikan hasil evaluasi dosen dalam pembelajaran (EDOM) berdasarkan
            monitoring dan evaluasi pembelajaran (Monev): skor butir Q1–Q15 disertai interval
            kepercayaan bootstrap, predikat per mata kuliah/dosen/kelas, serta analisis komentar
            mahasiswa yang telah disensor — dilengkapi sorotan utama dan usulan tindak lanjut
            sebagai bahan pertimbangan program studi.
          </p>
          <div className="hero-chips">
            <span className="chip">Metode: bootstrap cluster mahasiswa</span>
            <span className="chip">Cronbach's Alpha</span>
            <span className="chip">Komentar disensor &amp; dipseudonimkan</span>
            {health && (
              <span className="chip">
                API {health.status}
                {health.clustering_available ? ' · clustering tersedia' : ' · clustering MPNet opsional (nonaktif)'}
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
            <b>Hasil analisis terakhir Anda masih tersimpan di halaman ini</b>{' '}
            ({fmtInt(data.overview.n_analisis)} isian · rata-rata {fmt(data.overview.rata_rata)}).
            Tombol di samping hanya <b>membuka kembali</b> hasil tersebut — tidak menganalisis ulang
            dan tidak mengunggah berkas apa pun.
          </p>
          <button className="primary" onClick={keHalamanHasil}>Lihat Hasil Analisis Terakhir →</button>
        </div>
      )}

      <h2 className="mulai-judul">Pilih Cara Memulai</h2>
      <p className="muted mulai-intro">
        Baru pertama kali membuka? Mulailah dari kartu <b>kuning (nomor 2)</b> — tidak perlu menyiapkan
        berkas apa pun. Ketiga kartu ini satu-satunya pintu masuk; setiap kartu sudah menjelaskan
        kapan sebaiknya dipakai.
      </p>
      <div className="pilihan-grid" aria-label="Cara memulai">
        <article className="pilihan pilihan-teal">
          <span className="pilihan-nomor">1</span>
          <h3>Unggah File Anda</h3>
          <p><b>Untuk data asli.</b> Pakai bila Anda sudah memiliki berkas hasil ekspor Monev
            (.csv/.xlsx). Berkas dikirim ke server untuk dianalisis, lalu halaman hasil terbuka sendiri.</p>
          <label className="btn btn-pilih">
            <input ref={fileRef} type="file" className="sr-only" accept=".csv,.xlsx,.xls"
              onChange={(e) => setFile(e.target.files?.[0] || null)} />
            Pilih File (.csv / .xlsx)…
          </label>
          <span className="nama-file">{file ? `Terpilih: ${file.name}` : 'Belum ada berkas yang dipilih'}</span>
          <button className="btn-aksi primary" disabled={loading || !file}
            onClick={() => run(() => analyzeFile(file, opts))}>
            {loading ? 'Menganalisis…' : 'Analisis File'}
          </button>
          <span className="pilihan-hint">Tombol ini aktif setelah berkas dipilih di atas.</span>
        </article>

        <article className="pilihan pilihan-amber">
          {!data && <span className="badge-mulai">UNTUK PEMULA — MULAI DARI SINI</span>}
          <span className="pilihan-nomor">2</span>
          <h3>Coba Data Demo</h3>
          <p><b>Tanpa berkas apa pun.</b> Server langsung menganalisis data <b>contoh buatan</b> —
            semua angka ditandai “demo” dan bukan data mahasiswa asli. Cocok untuk latihan
            dan presentasi pertama.</p>
          <button className="btn-aksi btn-demo" disabled={loading}
            onClick={() => run(() => analyzeDemo(opts))}>Muat Data Demo</button>
          <span className="pilihan-hint">Klik ini, halaman hasil langsung terbuka.</span>
        </article>

        <article className="pilihan pilihan-biru">
          <span className="pilihan-nomor">3</span>
          <h3>Pelajari Formatnya Dulu</h3>
          <p><b>Hanya mengunduh contoh.</b> Berkas contohnya turun ke komputer Anda untuk dilihat
            kolom-kolomnya. Tidak ada analisis yang berjalan dan tidak ada data yang dikirim.</p>
          <a className="btn btn-aksi btn-aksi-netral" href={sampleCsvUrl}>Unduh CSV Demo</a>
          <span className="pilihan-hint">Setelah terbuka, unggah berkas itu kembali lewat kartu nomor 1 sebagai latihan.</span>
        </article>
      </div>

      <section className="card upload">
        <h2>Pengaturan Analisis <span className="opsional">(opsional — nilai bawaan sudah tepat)</span></h2>
        <p className="muted small intro-text">
          Keempat pengaturan di bawah ini <b>tidak wajib diubah</b> — untuk pemakaian pertama, biarkan apa adanya
          lalu kembali ke kartu nomor 1 atau 2 di atas. Berkas yang diterima: kolom <b>NIM, Nama, MK, Dosen,
          Q1–Q15, Komentar &amp; Saran</b> (.csv/.xlsx, maks {health?.max_upload_mb ?? 10} MB). Demi privasi,
          NIM/nama tidak pernah ditampilkan: diganti pseudonim (R001…) dan komentar disensor ([NIM]/[NAMA]/[DOSEN]).
        </p>
        <div className="opts opts-grid">
          <label>Min. isian kelompok <input type="number" min="1" value={opts.min_isian}
            onChange={(e) => setOpts({ ...opts, min_isian: Number(e.target.value) })} />
            <span className="hint">Kelompok berisi responden lebih sedikit dari angka ini ditandai “Indikatif” (belum cukup untuk disimpulkan).</span></label>
          <label>Bootstrap <select value={opts.n_boot} onChange={(e) => setOpts({ ...opts, n_boot: Number(e.target.value) })}>
            <option value={500}>500 (cepat)</option><option value={1000}>1000</option><option value={2000}>2000 (seperti notebook)</option>
          </select>
            <span className="hint">Dipakai menghitung kisaran wajar (CI 95%) dari rata-rata — makin besar makin teliti, makin lambat.</span></label>
          <label><input type="checkbox" checked={opts.hapus_isian_ganda}
            onChange={(e) => setOpts({ ...opts, hapus_isian_ganda: e.target.checked })} /> Tangani isian ganda (pakai terakhir)
            <span className="hint">Bila mahasiswa yang sama mengisi MK+dosen yang sama dua kali, hanya isian terakhir yang dipakai.</span></label>
          <label><input type="checkbox" checked={opts.enable_clustering}
            onChange={(e) => setOpts({ ...opts, enable_clustering: e.target.checked })} /> Clustering MPNet+K-Means (berat, butuh install opsional)
            <span className="hint">Mengelompokkan komentar ke tema topik. Boleh dibiarkan mati — analisis skor & komentar tetap jalan penuh.</span></label>
        </div>
        <p className="muted small">Selesai mengatur? Kembali ke kartu nomor 1 atau 2 di atas untuk menjalankan analisis.</p>
        {opts.enable_clustering && !health?.clustering_available && (
          <p className="warn">Peringatan: sentence-transformers tidak terpasang di server, clustering akan berstatus gagal (analisis inti tetap jalan). Lihat README: requirements-optional.txt.</p>
        )}
        {error && <p className="error">{error}</p>}
      </section>

      <section className="card tone-soft panduan">
        <h2>Panduan untuk Pembaca Baru</h2>
        <p className="muted small">Klik judul di bawah ini untuk membuka penjelasannya. Semua istilah dijelaskan dengan bahasa sehari-hari.</p>

        <details open>
          <summary>Bingung memilih tombol? Perbandingan keempat tombol utama</summary>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Tombol</th><th>Apa yang terjadi saat diklik</th><th>Kapan dipakai</th></tr></thead>
              <tbody>
                <tr>
                  <td><b>Analisis File</b><br /><span className="muted small">(di kartu nomor 1)</span></td>
                  <td>Berkas yang Anda pilih dikirim ke server lalu <b>dianalisis</b>; halaman hasil terbuka. Tombol ini baru aktif setelah berkas dipilih.</td>
                  <td>Anda sudah punya berkas Monev asli dan ingin hasilnya.</td>
                </tr>
                <tr>
                  <td><b>Muat Data Demo</b><br /><span className="muted small">(di kartu nomor 2)</span></td>
                  <td>Server menganalisis <b>data contoh buatan</b> — tidak ada berkas dari Anda yang dikirim. Halaman hasil langsung terbuka, semua angka berlabel “demo”.</td>
                  <td>Pertama kali membuka, latihan, atau presentasi awal.</td>
                </tr>
                <tr>
                  <td><b>Unduh CSV Demo</b><br /><span className="muted small">(di kartu nomor 3)</span></td>
                  <td><b>Hanya mengunduh</b> satu berkas contoh ke komputer Anda. Tidak ada analisis dan tidak ada data yang dikirim.</td>
                  <td>Ingin melihat bentuk kolom yang dibutuhkan sebelum menyiapkan berkas asli.</td>
                </tr>
                <tr>
                  <td><b>Lihat Hasil Analisis Terakhir</b><br /><span className="muted small">(pita di atas kartu, bila ada)</span></td>
                  <td><b>Membuka kembali</b> hasil yang sudah ada di halaman ini. Tidak menganalisis ulang dan tidak mengunggah apa pun — hanya berpindah halaman.</td>
                  <td>Anda sudah pernah menganalisis (berkas asli atau demo), sempat kembali ke halaman ini, lalu ingin melihat hasilnya lagi.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </details>

        <details>
          <summary>Cara menggunakan dasbor ini (3 langkah)</summary>
          <ol>
            <li><b>Pilih cara memulai</b> pada tiga kartu di atas: unggah file Anda, atau coba Data Demo terlebih dahulu.</li>
            <li><b>Klik “Analisis File”</b> (atau “Muat Data Demo”). Tunggu sebentar — prosesnya menghitung skor, predikat, dan membaca komentar.</li>
            <li><b>Halaman hasil akan terbuka sendiri.</b> Mulailah dari tab <b>Ringkasan</b>: baca kartu <i>Sorotan Utama</i>, lalu <i>Kesimpulan &amp; Rekomendasi</i>. Tab lain merinci per aspek, per mata kuliah/dosen/kelas, dan komentar. Untuk kembali ke halaman unggah, gunakan tombol <b>“← Kembali ke Unggahan”</b> di halaman hasil.</li>
          </ol>
        </details>

        <details>
          <summary>Kolom apa saja yang dibutuhkan? (dengan contoh)</summary>
          <p>Berkas (.csv/.xlsx) cukup berisi kolom-kolom berikut — urutannya bebas:</p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>NIM</th><th>Nama</th><th>MK</th><th>Dosen</th><th>Q1 s.d. Q15</th><th>Komentar &amp; Saran</th></tr></thead>
              <tbody><tr>
                <td>20250001</td><td>Mahasiswa Uji</td><td>Struktur Data</td><td>Dr. Contoh, M.T.</td>
                <td>5, 4, 5, 4, … (angka 1–5)</td><td>“Penjelasan materinya jelas dan mudah diikuti.”</td>
              </tr></tbody>
            </table>
          </div>
          <p className="muted small">Kolom “Rata-rata” dan “Predikat” dari formulir boleh ikut atau tidak — dasbor menghitungnya ulang sendiri. Kolom Q16 dan Semester bersifat opsional.</p>
        </details>

        <details>
          <summary>Istilah-istilah, dijelaskan sederhana</summary>
          <dl className="glosarium">
            <dt>Rata-rata skor &amp; Predikat</dt>
            <dd>Setiap mahasiswa menjawab 15 butir (Q1–Q15) dengan nilai 1–5. Rata-rata kelima belas nilai itu adalah skornya: di atas 4,20 disebut <b>Sangat Baik</b>, di atas 3,40 <b>Baik</b>, dan seterusnya.</dd>
            <dt>CI 95% (kisaran wajar)</dt>
            <dd>Taksiran batas bawah–atas dari rata-rata. Bila dua kelompok kisarannya jauh terpisah, perbedaannya cenderung nyata; bila tumpang tindih, jangan buru-buru menyimpulkan ada perbedaan.</dd>
            <dt>Cronbach's Alpha</dt>
            <dd>Ukuran apakah 15 butir pertanyaan bergerak bersama secara konsisten. Nilai mendekati 1 berarti sangat konsisten — tetapi nilai yang sangat tinggi juga bisa berarti jawaban terlalu seragam (efek halo).</dd>
            <dt>Indikatif (n &lt; batas)</dt>
            <dd>Kelompok dengan isian sedikit (bawaan: kurang dari 5). Angkanya ditampilkan apa adanya, tetapi jangan dijadikan dasar kesimpulan yang kuat.</dd>
            <dt>Keluhan / Saran &amp; Prioritas Tinggi</dt>
            <dd>Sistem membaca komentar kata per kata dan menandai bagian yang berbunyi keluhan atau saran. <b>Prioritas Tinggi</b> berarti keluhan itu muncul pada isian yang nilainya rendah atau berulang di mata kuliah yang sama — bagian inilah yang paling layak dibaca manual oleh program studi.</dd>
            <dt>Komentar tersensor</dt>
            <dd>Nama, NIM, email, dan nomor telepon yang tidak sengaja tertulis di komentar diganti tanda kurung seperti [NAMA] atau [DOSEN], supaya identitas tidak tersebar.</dd>
          </dl>
        </details>
      </section>

      {!data && !loading && <p className="muted">Unggah file atau klik “Muat Data Demo” untuk melihat dashboard.</p>}
      </>
      )}

      {view === 'hasil' && data && ov && (
        <div className="hasil-wrap" ref={hasilRef} id="hasil">
          <div className="header-hasil">
            <button className="btn-back" onClick={kembaliKeUnggahan}>← Kembali ke Unggahan</button>
            <div>
              <h2 className="judul-hasil">Hasil Analisis Keseluruhan</h2>
              <p className="muted small" style={{ margin: 0 }}>{proyekNote} · Hasil tersimpan sementara di server untuk unduhan (kedaluwarsa ±1 jam).</p>
            </div>
          </div>
          <div className="actions">
            <a className="btn primary" href={exportUrl(data.job_id, 'excel')}>Unduh Excel (laporan_EDOM.xlsx)</a>
            <a className="btn" href={exportUrl(data.job_id, 'ringkasan')}>Unduh Ringkasan Akhir (.txt)</a>
            <a className="btn" href={exportUrl(data.job_id, 'csv', 'hasil_per_aspek')}>CSV per aspek</a>
            <a className="btn" href={exportUrl(data.job_id, 'csv', 'saran_keluhan_tema')}>CSV tema</a>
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
                <Section tone="soft" title="Sorotan utama" note="Ringkasan otomatis dari hasil analisis — bacaan pertama untuk pimpinan dan dosen.">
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

              <Section title="Distribusi nilai & predikat" note="Skor resmi = rata-rata Q1–Q15 (Q16 bila ada dianalisis terpisah).">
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

              <Section title="Aspek terendah vs tertinggi" note="Perbedaan hanya dibaca bila CI 95% selisih tidak memuat 0.">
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
                  note="Disusun otomatis dari hasil di atas. Rekomendasi bersifat usulan awal — keputusan tindak lanjut tetap melalui verifikasi program studi. Klik “Cetak Laporan” untuk mencetak ringkasan ini.">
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
              <Section title="Rata-rata per aspek (Q1–Q15)" note="Teks butir mengikuti formulir resmi di notebook.">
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
              <Section title="Per dimensi (pengelompokan usulan)" note="Pengelompokan butir mengikuti DIMENSI di notebook; sesuaikan dengan instrumen resmi bila berbeda.">
                <DataTable rows={data.dimensi} columns={[
                  { key: 'dimensi', label: 'Dimensi' }, { key: 'butir', label: 'Butir' },
                  { key: 'rata_rata', label: 'Rata-rata', render: (r) => fmt(r.rata_rata) },
                  { key: 'ci_bawah', label: 'CI 95%', render: (r) => `${fmt(r.ci_bawah)} – ${fmt(r.ci_atas)}` },
                  { key: 'predikat', label: 'Predikat', badge: true }]} />
              </Section>
              <Section tone="warm" title="Profil dimensi (radar)" note="Lima dimensi usulan dari notebook. Skala sumbu 3,0–5,0 — dimensi yang menonjol ke luar berarti rata-rata lebih tinggi.">
                <RadarDimensi rows={data.dimensi} />
              </Section>
              <Section tone="soft" title="Heatmap aspek per mata kuliah"
                note="Satu baris = satu mata kuliah, satu kolom = aspek Q1–Q15. Sel merah muda menandai aspek-aspek yang perlu ditindaklanjuti pada MK tersebut.">
                <Heatmap data={data.heatmap} />
              </Section>
              <Section title="Reliabilitas instrumen">
                <p>Cronbach's Alpha: <b>{fmt(data.reliabilitas.alpha, 3)}</b> (n lengkap {fmtInt(data.reliabilitas.n_lengkap)}, {data.reliabilitas.n_butir} butir) — interpretasi: <b>{interpAlpha(data.reliabilitas.alpha)}</b>.
                  Alpha sangat tinggi dapat menandakan jawaban seragam (efek halo), bukan berarti butir mengukur hal berbeda.</p>
                {data.reliabilitas.q16
                  ? <p>Kepuasan umum {data.reliabilitas.q16.q}: rata-rata {fmt(data.reliabilitas.q16.rata_rata)}, korelasi Spearman dengan skor {fmt(data.reliabilitas.q16.korelasi_spearman_dengan_skor, 3)} (n={fmtInt(data.reliabilitas.q16.n)}).</p>
                  : <p className="muted">Q16 tidak ada di dataset — dilewati, sama seperti notebook.</p>}
                <DataTable rows={data.reliabilitas.korelasi_butir_total} columns={[
                  { key: 'pertanyaan', label: 'Butir' },
                  { key: 'korelasi_butir_total', label: 'Korelasi butir-total', render: (r) => fmt(r.korelasi_butir_total, 3) }]} />
              </Section>
            </>
          )}

          {tab === 'Per MK / Dosen / Kelas' && (
            <>
              <p className="muted small">Kelompok &lt; {data.config.min_isian} isian ditandai “Indikatif” dan tanpa CI. Urutan bukan peringkat kinerja.</p>
              <Section title="Perbandingan rata-rata antar mata kuliah (dengan CI 95%)"
                note="Hanya kelompok dengan data memadai yang memiliki garis CI. Posisi bukan peringkat kinerja — gunakan untuk melihat kelompok yang intervalnya jelas berada di bawah batas Sangat Baik (4,20).">
                <CiChart rows={data.per_mk.filter((r) => r.rata_rata != null)}
                  getLabel={(r) => `${r.mata_kuliah} (n=${r.n_isian})`}
                  getMean={(r) => r.rata_rata} getLo={(r) => r.ci_bawah} getHi={(r) => r.ci_atas} highlight={3} />
              </Section>
              <Section title="Per mata kuliah">
                <DataTable rows={data.per_mk} searchKeys={['mata_kuliah']} columns={kelCols('mata_kuliah', 'Mata kuliah')} />
              </Section>
              <Section title="Per dosen">
                <DataTable rows={data.per_dosen} searchKeys={['dosen']} columns={kelCols('dosen', 'Dosen')}
                  caption="Hanya untuk evaluasi internal; bukan pemeringkatan kinerja dosen." />
              </Section>
              <Section title="Per kelas (MK × dosen)">
                <DataTable rows={data.per_kelas} searchKeys={['kelas']} columns={kelCols('kelas', 'Kelas')} />
              </Section>
              {data.per_semester && (
                <Section title="Per semester">
                  <DataTable rows={data.per_semester} searchKeys={['semester']} columns={kelCols('semester', 'Semester')} />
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
              <Section title="Tema keluhan & saran" note="Deteksi berbasis aturan kata/frasa (bukan sentimen). Satu komentar dapat memuat keluhan + saran.">
                {data.temuan.tema.length > 0 ? (
                  <TemaChart rows={data.temuan.tema} />
                ) : <p className="muted">Tidak ada temuan terdeteksi.</p>}
                <DataTable rows={data.temuan.tema} columns={[
                  { key: 'tema', label: 'Tema' }, { key: 'jumlah_komentar', label: 'Komentar' },
                  { key: 'komentar_keluhan', label: 'Keluhan' }, { key: 'komentar_saran', label: 'Saran' },
                  { key: 'prioritas_tinggi', label: 'Prioritas tinggi' },
                  { key: 'rata_skor_isian', label: 'Rata skor isian', render: (r) => fmt(r.rata_skor_isian) },
                  { key: 'persen_dari_komentar', label: '% komentar', render: (r) => `${fmt(r.persen_dari_komentar, 1)}%` }]} />
              </Section>
              <Section title="Prioritas tinggi — untuk dibaca manual" note="Nama dosen disamarkan (Dosen-001…) seperti Sel 15 notebook. Kutipan sudah tersensor.">
                {data.temuan.prioritas_tinggi.map((r, i) => (
                  <div className="finding" key={i}>
                    <div className="finding-head"><Badge text={r.jenis} /><b>{r.tema}</b>
                      <span className="muted">{r.mata_kuliah} · {r.dosen_anonim} · skor {fmt(r.rata_rata)} · serupa di MK ini: {fmtInt(r.n_isian_serupa_mk)} isian</span></div>
                    <p>“{r.segmen}”</p>
                  </div>
                ))}
                {data.temuan.prioritas_tinggi.length === 0 && <p className="muted">Tidak ada klausa prioritas tinggi.</p>}
              </Section>
              <Section title="Rekomendasi tindak lanjut awal (perlu verifikasi prodi)">
                <DataTable rows={data.temuan.rekomendasi} searchKeys={['tema']} columns={[
                  { key: 'tema', label: 'Tema' }, { key: 'jumlah_komentar', label: 'Komentar' },
                  { key: 'prioritas_tinggi', label: 'Prioritas tinggi' }, { key: 'mk_terbanyak', label: 'MK terbanyak' },
                  { key: 'usulan_awal_tindak_lanjut', label: 'Usulan tindak lanjut' },
                  { key: 'status_validasi_prodi', label: 'Status' }]} />
              </Section>
              <Section title="Kata teratas dalam komentar" note="Frekuensi/TF-IDF ≠ sentimen positif/negatif. Negasi (tidak/belum/kurang) dipertahankan.">
                <div className="grid2">
                  <div><h3>Frekuensi</h3>
                    <HBars rows={data.komentar.kata_top_frekuensi} getLabel={(r) => r.kata} getValue={(r) => r.frekuensi} color="#0f766e" /></div>
                  <div><h3>Rata-rata TF-IDF</h3>
                    <DataTable rows={data.komentar.kata_top_tfidf.slice(0, 10)} columns={[
                      { key: 'kata', label: 'Kata' }, { key: 'rata_tfidf', label: 'Rata TF-IDF', render: (r) => fmt(r.rata_tfidf, 4) },
                      { key: 'frekuensi', label: 'Frekuensi' }]} /></div>
                </div>
              </Section>
              <Section title={`Isian berskor ≤ ${fmt(data.skor_rendah.batas)} — dibaca manual`} note={`Tanpa komentar: ${fmtInt(data.skor_rendah.tanpa_komentar)} isian. Tak tertangkap aturan (berkomentar tapi tak ditandai): ${fmtInt(data.skor_rendah.tak_tertangkap_jumlah)}.`}>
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
              <Section title="Penyeragaman nama" note="Tidak menggabungkan nama mirip secara otomatis — cek pasangan mirip di bawah sebelum memakai koreksi manual.">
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
              <Section title="Uji kesesuaian klasifikasi otomatis" note={data.validasi.catatan}>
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
                    <p className="muted small">Unduh “Sampel validasi” dari Excel untuk diisi label manual oleh validator.</p>
                  </div>
                </div>
              </Section>
            </>
          )}

          {tab === 'Topik Komentar' && (
            <Section title="Clustering topik komentar (MPNet + K-Means)" note="Cluster = kemiripan komentar, bukan kategori mutlak. Silhouette rendah = pemisahan lemah.">
              {data.topik.status !== 'ok' ? (
                <p className={data.topik.status === 'failed' ? 'error' : 'muted'}>
                  Status: <b>{data.topik.status}</b> — {data.topik.alasan}
                  {' '}Komentar tersedia untuk clustering: {fmtInt(data.topik.n_komentar ?? data.komentar.dipakai)}.
                </p>
              ) : (
                <>
                  <p>Model {data.topik.model_embedding} · K={data.topik.k} · silhouette {fmt(data.topik.silhouette_cosine, 4)} · ARI antar-seed {fmt(data.topik.ari_rata_rata, 4)}</p>
                  <HBars rows={data.topik.profil} getLabel={(r) => r.nama_topik} getValue={(r) => r.jumlah_komentar} color="#7c3aed" />
                  <DataTable rows={data.topik.profil} columns={[
                    { key: 'cluster', label: 'Cluster' }, { key: 'nama_topik', label: 'Topik (interpretasi)' },
                    { key: 'jumlah_komentar', label: 'Komentar' }, { key: 'persen', label: '%', render: (r) => `${fmt(r.persen, 1)}%` },
                    { key: 'rata_skor_isian', label: 'Rata skor', render: (r) => fmt(r.rata_skor_isian) },
                    { key: 'kata_kunci', label: 'Kata kunci' }]} />
                  {Object.entries(data.topik.representatif || {}).map(([c, texts]) => (
                    <div key={c}><h3>Representatif cluster {c}</h3>
                      {texts.map((t, i) => <p key={i} className="finding">“{t}”</p>)}</div>
                  ))}
                </>
              )}
            </Section>
          )}

          <footer className="muted small">
            Catatan notebook dipertahankan: hasil per dosen bukan peringkat kinerja · deteksi keluhan/saran berbasis aturan dan butuh validasi manusia ·
            periksa berkas ekspor (Excel “PRIVAT”: memuat nama dosen &amp; ID pseudonim, bukan NIM/nama mahasiswa) sebelum dibagikan.
          </footer>
        </div>
      )}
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
    : alpha >= 0.9 ? 'sangat tinggi (perlu dicatat kemungkinan efek halo)'
    : alpha >= 0.8 ? 'baik' : alpha >= 0.7 ? 'memadai' : 'perlu perhatian';
  const cards = [
    { tone: 'good', label: 'Aspek terkuat', value: `${band.tertinggi.q} · ${fmt(band.tertinggi.rata_rata)}`,
      sub: tinggi?.teks_pertanyaan || '' },
    { tone: 'warn', label: 'Aspek perlu perhatian', value: `${band.terendah.q} · ${fmt(band.terendah.rata_rata)}`,
      sub: rendah?.teks_pertanyaan || '' },
    { tone: 'good', label: 'Predikat Sangat Baik', value: `${fmt(sb?.persen ?? 0, 1)}% isian`,
      sub: `rata-rata keseluruhan ${fmt(ov.rata_rata)} (CI ${fmt(ov.ci_bawah)}–${fmt(ov.ci_atas)})` },
    { tone: 'warn', label: 'Keluhan terbanyak', value: temaKeluhan ? `${temaKeluhan.komentar_keluhan} komentar` : '—',
      sub: temaKeluhan ? temaKeluhan.tema : 'tidak ada tema keluhan terdeteksi' },
    { tone: 'bad', label: 'Perlu dibaca manual', value: `${fmtInt(prioriTinggi)} klausa`,
      sub: `prioritas tinggi · skor rendah ≤3,40: ${fmtInt(d.skor_rendah.jumlah)} isian` },
    { tone: 'netral', label: "Reliabilitas (Cronbach's Alpha)", value: fmt(alpha, 3),
      sub: `${alphaText} · n lengkap ${fmtInt(d.reliabilitas.n_lengkap)}` },
  ];
  const kesimpulan = [
    `Secara umum pembelajaran dinilai ${ov.rata_rata > 4.2 ? 'Sangat Baik' : ov.rata_rata > 3.4 ? 'Baik' : 'Cukup'} dengan rata-rata ${fmt(ov.rata_rata)} dari 5 (CI 95% ${fmt(ov.ci_bawah)}–${fmt(ov.ci_atas)}); ${fmt(sb?.persen ?? 0, 1)}% isian berpredikat Sangat Baik dari ${fmtInt(ov.n_analisis)} isian (${fmtInt(ov.n_mahasiswa)} mahasiswa).`,
    `Aspek terkuat adalah ${band.tertinggi.q} (${fmt(band.tertinggi.rata_rata)}) dan yang paling perlu diperhatikan adalah ${band.terendah.q} (${fmt(band.terendah.rata_rata)}); selisih keduanya ${fmt(band.selisih)} poin dan ${band.jelas ? 'perbedaannya cukup jelas (CI selisih tidak memuat 0)' : 'perbedaannya belum cukup jelas bila dibaca dari CI selisih'}.`,
    dimRen ? `Dimensi dengan rata-rata terendah adalah ${dimRen.dimensi} (${fmt(dimRen.rata_rata)}), sehingga materi dan media pendukung pada dimensi ini layak menjadi fokus perbaikan pertama.` : '',
    temaKeluhan ? `Dari komentar mahasiswa, keluhan paling banyak terkelompok pada tema “${temaKeluhan.tema}” (${fmtInt(temaKeluhan.komentar_keluhan)} komentar), dengan total ${fmtInt(prioriTinggi)} klausa prioritas tinggi yang sebaiknya dibaca dan diverifikasi manual oleh program studi.` : '',
    `Instrumen memiliki reliabilitas Cronbach's Alpha ${fmt(alpha, 3)} (${alphaText}); hasil seluruhnya bersifat deskriptif — kelompok kecil bersifat indikatif, hasil per dosen bukan peringkat kinerja, dan klasifikasi keluhan/saran masih berbasis aturan kata kunci yang menunggu validasi manusia.`,
  ].filter(Boolean);
  cards.kesimpulan = kesimpulan;
  return cards;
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
