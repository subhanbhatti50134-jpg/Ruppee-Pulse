import { defineConfig, createLogger } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const API_TARGET = process.env.VITE_API_TARGET || 'http://127.0.0.1:8010'

// When a browser tab refreshes, closes, or the HMR client reconnects, the dev
// proxy can hit ECONNABORTED/ECONNRESET/EPIPE writing to a dead socket. Those
// are harmless disconnects, not backend failures — don't spam the log with them.
// Real problems (e.g. ECONNREFUSED when the backend is down) still get logged.
const BENIGN_PROXY_ERRORS = new Set([
  'ECONNABORTED',
  'ECONNRESET',
  'EPIPE',
  'ERR_STREAM_DESTROYED',
  'ERR_SOCKET_CLOSED',
])

const baseLogger = createLogger()
const baseError = baseLogger.error.bind(baseLogger)
const logger = {
  ...baseLogger,
  error(msg, options) {
    const err = options?.error
    if (err && BENIGN_PROXY_ERRORS.has(err.code) && /proxy( socket)? error/.test(msg)) return
    baseError(msg, options)
  },
}

export default defineConfig({
  customLogger: logger,
  plugins: [
    react(),
    tailwindcss(),
  ],
  server: {
    proxy: {
      '/api': { target: API_TARGET, changeOrigin: true },
      '/ws': { target: API_TARGET, ws: true, changeOrigin: true },
    },
  },
})
