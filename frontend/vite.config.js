import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/health': 'http://127.0.0.1:8000',
      '/cameras': 'http://127.0.0.1:8000',
      '/zones': 'http://127.0.0.1:8000',
      '/events': 'http://127.0.0.1:8000',
      '/incidents': 'http://127.0.0.1:8000',
      '/analytics': 'http://127.0.0.1:8000',
      '/video_feed': 'http://127.0.0.1:8000',
      '/clips': 'http://127.0.0.1:8000',
      '/snapshots': 'http://127.0.0.1:8000',
      '/api': 'http://127.0.0.1:8000',
      '/ws': {
        target: 'ws://127.0.0.1:8000',
        ws: true,
      },
    },
  },
})
