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
export function HBars({ rows, getLabel, getValue, getSuffix = () => '', max, color = '#0f766e' }) {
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
        const color = isLow ? '#b91c1c' : isHigh ? '#15803d' : '#0f766e';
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
      <p className="muted small">Titik = rata-rata, garis = CI 95% bootstrap. Merah = {highlight} terendah, hijau = {highlight} tertinggi.</p>
    </div>
  );
}

export function Section({ title, children, note }) {
  return (
    <section className="card">
      <h2>{title}</h2>
      {note && <p className="muted small">{note}</p>}
      {children}
    </section>
  );
}
