import { createApiBaseUrlResolver } from '@408zhentiqiang/frontend-shared/api-base-url'

export const resolveApiBaseUrl = createApiBaseUrlResolver({ env: import.meta.env })
