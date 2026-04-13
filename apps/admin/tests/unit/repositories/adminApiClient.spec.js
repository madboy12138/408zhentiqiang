import { afterEach, describe, expect, it, vi } from 'vitest'

async function loadClientModule() {
  vi.resetModules()
  return await import('../../../src/repositories/adminApiClient.js')
}

function jsonResponse(payload = {}) {
  return new Response(JSON.stringify(payload), {
    status: 200,
    headers: { 'Content-Type': 'application/json' }
  })
}

describe('adminApiClient', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllEnvs()
    vi.unstubAllGlobals()
  })

  it('prefers same-origin API base when admin is served from a public host', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    vi.stubGlobal('window', {
      location: {
        origin: 'https://admin.example.test',
        hostname: 'admin.example.test'
      }
    })
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    const { requestAdminJson, resolveAdminApiBaseUrl } = await loadClientModule()

    expect(resolveAdminApiBaseUrl()).toBe('https://admin.example.test')
    await requestAdminJson('/api/v1/admin/me', { query: { preview: '1' } })
    expect(fetchMock).toHaveBeenCalledWith(
      'https://admin.example.test/api/v1/admin/me?preview=1',
      expect.objectContaining({ method: 'GET' })
    )
  })
})
