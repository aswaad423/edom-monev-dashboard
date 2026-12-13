const BASE = import.meta.env.VITE_API_BASE || '';

async function parse(res) {
  if (!res.ok) {
    let msg = `Error ${res.status}`;
    try {
      const j = await res.json();
      msg = j.detail || msg;
    } catch { /* abaikan */ }
    throw new Error(msg);
  }
  return res.json();
}

export async function analyzeFile(file, opts) {
  const fd = new FormData();
  fd.append('file', file);
  Object.entries(opts).forEach(([k, v]) => fd.append(k, String(v)));
  return parse(await fetch(`${BASE}/api/analyze`, { method: 'POST', body: fd }));
}

export async function analyzeDemo(opts) {
  const fd = new FormData();
  fd.append('enable_clustering', String(opts.enable_clustering ?? false));
  return parse(await fetch(`${BASE}/api/demo`, { method: 'POST', body: fd }));
}

export async function getHealth() {
  return parse(await fetch(`${BASE}/api/health`));
}

export const exportUrl = (jobId, kind, table) =>
  `${BASE}/api/jobs/${jobId}/export/${kind}${table ? `/${table}` : ''}`;

export const sampleCsvUrl = `${BASE}/api/sample-csv`;
