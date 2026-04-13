import { createMarkdownRenderer } from '@408zhentiqiang/frontend-shared/markdown'
import { resolveApiBaseUrl } from './apiBaseUrl'

export const renderMarkdown = createMarkdownRenderer({ resolveApiBaseUrl })
