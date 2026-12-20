import { useMemo, useState } from 'react';

export const fmt = (v, d = 2) =>
  v === null || v === undefined || v === '' ? '—' : Number(v).toFixed(d);
export const fmtInt = (v) =>
  v === null || v === undefined || v === '' ? '—' : new Intl.NumberFormat('id-ID').format(Number(v));

export function Kpi({ label, value, sub }) {
  return (
    <div className="kpi">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  );
}

export function Badge({ text }) {
  const cls = /Sangat Baik|Memadai/.test(text || '')
    ? 'badge ok'
    : /Indikatif|Baik/.test(text || '')
      ? 'badge warn'
      : /Tinggi|Kurang|Tidak/.test(text || '')
        ? 'badge bad'
        : 'badge';
  return <span className={cls}>{text}</span>;
}

export function DataTable({ columns, rows, searchKeys = [], caption }) {
  const [q, setQ] = useState('');
  const filtered = useMemo(() => {
    if (!q.trim()) return rows || [];
    const s = q.toLowerCase();
    return (rows || []).filter((r) =>
      searchKeys.some((k) => String(r[k] ?? '').toLowerCase().includes(s)));
  }, [rows, q, searchKeys]);

  return (
    <div>
      {searchKeys.length > 0 && (
        <input className="search" placeholder={`Cari di tabel… (${filtered.length} baris)`}
          value={q} onChange={(e) => setQ(e.target.value)} />
      )}
      {caption && <p className="muted small">{caption}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr>{columns.map((c) => <th key={c.key}>{c.label}</th>)}</tr></thead>
          <tbody>
            {filtered.map((r, i) => (
              <tr key={i}>
                {columns.map((c) => (
                  <td key={c.key}>
                    {c.badge ? <Badge text={c.render ? c.render(r) : r[c.key]} />
                      : c.render ? c.render(r) : (r[c.key] ?? '—')}
                  </td>
                ))}
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr><td colSpan={columns.length} className="muted">Tidak ada data.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Grafik batang horizontal sederhana (label + bar + nilai). */
export function HBars({ rows, getLabel, getValue, getSuffix = () => '', max, color = '#1d4ed8' }) {
  const m = max ?? Math.max(...rows.map(getValue).filter((v) => v != null), 1);
  return (
    <div className="hbars">
      {rows.map((r, i) => {
        const v = getValue(r);
        return (
          <div className="hbar-row" key={i}>
            <div className="hbar-label" title={getLabel(r)}>{getLabel(r)}</div>
            <div className="hbar-track">
              <div className="hbar-fill" style={{ width: `${v == null ? 0 : (v / m) * 100}%`, background: color }} />
            </div>
            <div className="hbar-val">{v == null ? '—' : `${fmt(v, Number.isInteger(m) && v > 10 ? 0 : 2)}${getSuffix(r)}`}</div>
          </div>
        );
      })}
    </div>
  );
}

/** Titik rata-rata + garis CI 95% (seperti plot aspek notebook). */
export function CiChart({ rows, getLabel, getMean, getLo, getHi, highlight = 3 }) {
  const vals = rows.flatMap((r) => [getLo(r), getHi(r), getMean(r)]).filter((v) => v != null);
  const lo = Math.floor((Math.min(...vals, 1) - 0.15) * 2) / 2;
  const hi = 5;
  const sorted = [...rows].sort((a, b) => getMean(a) - getMean(b));
  const pct = (v) => `${((v - lo) / (hi - lo)) * 100}%`;
  return (
    <div className="ci-chart">
      {sorted.map((r, i) => {
        const mean = getMean(r), a = getLo(r), b = getHi(r);
        const isLow = i < highlight, isHigh = i >= sorted.length - highlight;
        const color = isLow ? '#d97706' : isHigh ? '#1d4ed8' : '#94a3b8';
        return (
          <div className="ci-row" key={i}>
            <div className="ci-label" title={getLabel(r)}>{getLabel(r)}</div>
            <div className="ci-track">
              {a != null && b != null && (
                <div className="ci-bar" style={{ left: pct(a), width: `${((b - a) / (hi - lo)) * 100}%`, background: color }} />
              )}
              <div className="ci-dot" style={{ left: pct(mean), background: color }} title={`${fmt(mean)}`} />
            </div>
            <div className="ci-val">{fmt(mean)}</div>
          </div>
        );
      })}
      <p className="muted small">Titik = rata-rata, garis = CI 95% bootstrap. Emas = {highlight} terendah, biru = {highlight} tertinggi.</p>
    </div>
  );
}

const WARNA_PREDIKAT = {
  'Sangat Baik': '#1d4ed8', 'Baik': '#60a5fa', 'Cukup Baik': '#f5b301',
  'Kurang Baik': '#d97706', 'Tidak Baik': '#94a3b8',
};

/** Donut distribusi predikat (SVG, tanpa library). */
export function DonutPredikat({ rows }) {
  const r = 52, c = 2 * Math.PI * r;
  const total = rows.reduce((s, x) => s + (x.jumlah_isian || 0), 0);
  let offset = 0;
  const seg = rows.filter((x) => x.jumlah_isian > 0).map((x) => {
    const frac = total ? x.jumlah_isian / total : 0;
    const segm = { ...x, frac, dash: frac * c, off: offset };
    offset += frac * c;
    return segm;
  });
  const sb = rows.find((x) => x.predikat === 'Sangat Baik');
  return (
    <div className="donut-wrap">
      <svg viewBox="0 0 140 140" className="donut" role="img" aria-label="Distribusi predikat">
        <circle cx="70" cy="70" r={r} fill="none" stroke="#e8effa" strokeWidth="20" />
        {seg.map((s, i) => (
          <circle key={i} cx="70" cy="70" r={r} fill="none" strokeWidth="20"
            stroke={WARNA_PREDIKAT[s.predikat] || '#94a3b8'}
            strokeDasharray={`${Math.max(s.dash - 1.5, 0)} ${c - s.dash + 1.5}`}
            strokeDashoffset={-s.off} transform="rotate(-90 70 70)" />
        ))}
        <text x="70" y="66" textAnchor="middle" className="donut-big">{total ? `${fmt(sb?.persen ?? 0, 1)}%` : '—'}</text>
        <text x="70" y="84" textAnchor="middle" className="donut-small">Sangat Baik</text>
      </svg>
      <ul className="donut-legend">
        {rows.map((x, i) => (
          <li key={i}><span className="dot" style={{ background: WARNA_PREDIKAT[x.predikat] || '#94a3b8' }} />
            {x.predikat}: <b>{fmtInt(x.jumlah_isian)}</b> ({fmt(x.persen, 1)}%)</li>
        ))}
      </ul>
    </div>
  );
}

/** Radar dimensi (SVG poligon), skala domain ditampilkan agar tidak menyesatkan. */
export function RadarDimensi({ rows }) {
  const lo = 3.0, hi = 5.0, cx = 170, cy = 120, R = 82;
  const n = rows.length;
  const pt = (i, v) => {
    const a = (Math.PI * 2 * i) / n - Math.PI / 2;
    const rad = ((v - lo) / (hi - lo)) * R;
    return [cx + rad * Math.cos(a), cy + rad * Math.sin(a)];
  };
  const labelPt = (i) => {
    const a = (Math.PI * 2 * i) / n - Math.PI / 2;
    return [cx + (R + 16) * Math.cos(a), cy + (R + 16) * Math.sin(a)];
  };
  const poly = rows.map((r, i) => pt(i, Math.max(lo, Math.min(hi, r.rata_rata))).join(',')).join(' ');
  const grid = [3.5, 4.0, 4.5, 5.0].map((v) =>
    rows.map((_, i) => pt(i, v).join(',')).join(' '));
  return (
    <svg viewBox="0 0 340 240" className="radar" role="img" aria-label="Radar dimensi">
      {grid.map((g, i) => <polygon key={i} points={g} className="radar-grid" />)}
      <polygon points={poly} className="radar-area" />
      {rows.map((r, i) => {
        const [x, y] = pt(i, Math.max(lo, Math.min(hi, r.rata_rata)));
        const [lx, ly] = labelPt(i);
        return (<g key={i}><circle cx={x} cy={y} r="3.5" className="radar-dot" />
          <text x={lx} y={ly} textAnchor="middle" className="radar-lab">{r.dimensi.split(' ')[0]}… {fmt(r.rata_rata)}</text></g>);
      })}
      <text x={cx} y={cy - R - 2} textAnchor="middle" className="radar-note">skala 3,0–5,0</text>
    </svg>
  );
}

/** Heatmap MK x aspek: emas muda = rendah, biru muda = tinggi (palet biru–putih–emas). */
export function Heatmap({ data }) {
  if (!data?.rows?.length) return <p className="muted">Tidak ada mata kuliah dengan isian memadai untuk heatmap.</p>;
  const warna = (v) => {
    if (v == null) return '#f1f5fb';
    const t = Math.max(0, Math.min(1, (v - 3.4) / 1.6));
    const campur = (a, b, k) => a.map((c, i) => Math.round(c + (b[i] - c) * k));
    const emas = [253, 230, 168], putih = [255, 255, 255], biru = [190, 214, 250];
    const rgb = t < 0.5 ? campur(emas, putih, t * 2) : campur(putih, biru, (t - 0.5) * 2);
    return `rgb(${rgb.join(',')})`;
  };
  return (
    <div className="table-wrap">
      <table className="heatmap">
        <thead><tr><th>Mata kuliah</th>{data.q.map((qq) => <th key={qq}>{qq}</th>)}<th>Rata-rata</th></tr></thead>
        <tbody>
          {data.rows.map((row) => (
            <tr key={row.mata_kuliah}><th>{row.mata_kuliah}</th>
              {row.values.map((v, i) => (
                <td key={i} style={{ background: warna(v) }} title={`${row.mata_kuliah} — ${data.q[i]}: ${v == null ? '—' : fmt(v)}`}>
                  {v == null ? '—' : fmt(v)}</td>))}
              <td><b>{fmt(row.rata_rata)}</b></td></tr>))}
        </tbody>
      </table>
      <p className="muted small">Warna lebih emas = rata-rata aspek lebih rendah, lebih biru = lebih tinggi (skala 3,4–5,0). Hanya MK dengan ≥ batas isian minimal.</p>
    </div>
  );
}

export function Section({ title, children, note, tone }) {
  return (
    <section className={`card${tone ? ` tone-${tone}` : ''}`}>
      <h2>{title}</h2>
      {note && <p className="muted small">{note}</p>}
      {children}
    </section>
  );
}
