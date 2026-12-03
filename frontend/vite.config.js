import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// During development run the Python server (python server.py) on :8765 and `npm run dev`.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8765' } },
  build: { outDir: 'dist', emptyOutDir: true },
})
