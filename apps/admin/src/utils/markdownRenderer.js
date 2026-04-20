import { createMarkdownRenderer } from '@zhentiqiang/frontend-shared/markdown'
import { resolveAdminApiBaseUrl } from '../repositories/adminApiClient'

export const renderMarkdown = createMarkdownRenderer({ resolveApiBaseUrl: resolveAdminApiBaseUrl })
