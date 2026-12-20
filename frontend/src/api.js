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

export async function analyzeFiles(files, opts, fileSemesters = []) {
  const fd = new FormData();
  files.forEach((f, i) => {
    fd.append('files', f);
    fd.append('semester_berkas', fileSemesters[i] || '');
  });
  Object.entries(opts).forEach(([k, v]) => fd.append(k, String(v)));
  return parse(await fetch(`${BASE}/api/analyze-banyak`, { method: 'POST', body: fd }));
}

export async function analyzeDemo(opts) {
  const fd = new FormData();
  fd.append('enable_clustering', String(opts.enable_clustering ?? false));
  return parse(await fetch(`${BASE}/api/demo`, { method: 'POST', body: fd }));
}

export async function gantiSemester(jobId, semester) {
  const fd = new FormData();
  fd.append('semester', semester || '');
  return parse(await fetch(`${BASE}/api/jobs/${jobId}/semester`, { method: 'POST', body: fd }));
}

export async function tetapkanSemester(jobId, semester) {
  const fd = new FormData();
  fd.append('semester', semester);
  return parse(await fetch(`${BASE}/api/jobs/${jobId}/tetapkan-semester`, { method: 'POST', body: fd }));
}

export async function generateLaporan(jobId, apiKey = '') {
  const fd = new FormData();
  if (apiKey) fd.append('api_key', apiKey);
  return parse(await fetch(`${BASE}/api/jobs/${jobId}/laporan-ai`, { method: 'POST', body: fd }));
}

export async function getHealth() {
  return parse(await fetch(`${BASE}/api/health`));
}

export const exportUrl = (jobId, kind, table) =>
  `${BASE}/api/jobs/${jobId}/export/${kind}${table ? `/${table}` : ''}`;

export const sampleCsvUrl = `${BASE}/api/sample-csv`;
