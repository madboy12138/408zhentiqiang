import { createApiBaseUrlResolver } from '@zhentiqiang/frontend-shared/api-base-url'

export const resolveApiBaseUrl = createApiBaseUrlResolver({ env: import.meta.env })
