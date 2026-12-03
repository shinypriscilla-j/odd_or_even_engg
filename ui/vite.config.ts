import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// The API sends no CORS headers, so in development the screen reaches it through this proxy.
export default defineConfig(({ mode }) => {
  const target = loadEnv(mode, process.cwd(), '').API_PROXY_TARGET
  return {
    plugins: [react()],
    server: target
      ? { proxy: { '/odd-even-checks': { target, changeOrigin: true } } }
      : {},
  }
})
