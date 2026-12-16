import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Mirrors production's Vercel rewrite (see vercel.json): the frontend
    // always calls a same-origin "/api" path, proxied here to the local
    // backend - keeps dev and prod on the same cookie-origin behavior
    // instead of talking cross-origin to 127.0.0.1:8003 directly, which
    // would reintroduce the exact SameSite=None third-party-cookie issue
    // this whole setup exists to avoid.
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8003",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
})
