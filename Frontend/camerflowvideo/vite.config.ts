import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react({
      babel: {
        plugins: [['babel-plugin-react-compiler']],
      },
    }),
  ],
  server: {
    watch: {
      usePolling: true,
    },
    host: true, // Nécessaire pour Docker (écoute sur 0.0.0.0)
    port: 5173,
    allowedHosts: [
      'localhost',
      '127.0.0.1',
    ],
    proxy: {
      // Le frontend parle au backend local en bare-metal
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      "/v1": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
})
