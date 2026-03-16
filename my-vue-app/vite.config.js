import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  build: {
    rollupOptions: {
      input: {
        main: path.resolve(__dirname, 'index.html'),
        admin: path.resolve(__dirname, 'admin/index.html')
      },
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return

          if (id.includes('/node_modules/vue') || id.includes('/node_modules/@vue/')) {
            return 'vendor-vue'
          }

          if (
            id.includes('/node_modules/markdown-it') ||
            id.includes('/node_modules/markdown-it-texmath')
          ) {
            return 'vendor-markdown'
          }

          if (id.includes('/node_modules/katex')) {
            return 'vendor-katex'
          }

          if (id.includes('/node_modules/dompurify')) {
            return 'vendor-sanitize'
          }

          return 'vendor-misc'
        }
      }
    }
  }
})
