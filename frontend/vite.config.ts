import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiPath = env.VITE_API_BASE_URL || '/api/v1'
  return {
    plugins: [vue()],
    base: env.VITE_BASE_PATH || '/',
    server: {
      port: 5173,
      strictPort: true,
      proxy: apiPath.startsWith('/')
        ? { [apiPath]: { target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000' } }
        : undefined,
    },
  }
})
