import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Dev: frontend :5173, FastAPI :8000 (proxy /api). Produksi: hasil build diserve FastAPI/Docker.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
  build: { outDir: 'dist' },
});
