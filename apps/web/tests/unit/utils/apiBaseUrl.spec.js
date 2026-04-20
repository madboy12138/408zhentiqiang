import { describe, expect, it } from 'vitest'
import { createApiBaseUrlResolver } from '@zhentiqiang/frontend-shared/api-base-url'

describe('createApiBaseUrlResolver', () => {
  it('prefers explicit VITE_API_BASE_URL in production preview mode', () => {
    const resolveApiBaseUrl = createApiBaseUrlResolver({
      env: {
        PROD: true,
        VITE_API_BASE_URL: 'https://api.example.com/'
      },
      windowObject: {
        location: {
          origin: 'https://preview.example.com',
          hostname: 'preview.example.com'
        }
      }
    })

    expect(resolveApiBaseUrl()).toBe('https://api.example.com')
  })

  it('prefers explicit VITE_API_BASE_URL for non-loopback public dev access', () => {
    const resolveApiBaseUrl = createApiBaseUrlResolver({
      env: {
        PROD: false,
        VITE_API_BASE_URL: 'https://api.example.com/'
      },
      windowObject: {
        location: {
          origin: 'https://preview.example.com',
          hostname: 'preview.example.com'
        }
      }
    })

    expect(resolveApiBaseUrl()).toBe('https://api.example.com')
  })

  it('falls back to browser origin when no explicit base is provided in production', () => {
    const resolveApiBaseUrl = createApiBaseUrlResolver({
      env: {
        PROD: true
      },
      windowObject: {
        location: {
          origin: 'https://preview.example.com/',
          hostname: 'preview.example.com'
        }
      }
    })

    expect(resolveApiBaseUrl()).toBe('https://preview.example.com')
  })
})
