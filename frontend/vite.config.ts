import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Development only: the built demo is served by FastAPI on the same origin (Architecture §13.5).
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
});
