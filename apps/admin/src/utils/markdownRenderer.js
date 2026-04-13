import { createMarkdownRenderer } from '@408zhentiqiang/frontend-shared/markdown'
import { resolveAdminApiBaseUrl } from '../repositories/adminApiClient'

export const renderMarkdown = createMarkdownRenderer({ resolveApiBaseUrl: resolveAdminApiBaseUrl })
