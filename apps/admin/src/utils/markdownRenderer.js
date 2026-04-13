import { createMarkdownRenderer } from '@408zhentiqiang/frontend-shared/markdown'

function resolveAdminApiBaseUrl() {
  return String(import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000')
    .trim()
    .replace(/\/+$/, '')
}

export const renderMarkdown = createMarkdownRenderer({ resolveApiBaseUrl: resolveAdminApiBaseUrl })
