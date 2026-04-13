import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../src/adapters/authSessionStorage', () => ({
  clearAuthSession: vi.fn(),
  readAuthSession: vi.fn(() => null),
  writeAuthSession: vi.fn()
}))

import { requestJson } from '../../../src/services/apiClient'

describe('apiClient network errors', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('maps fetch rejections to the caller fallback message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(
      requestJson('/api/v1/exams/sessions/7/answers/q-subjective/ocr/retry', {
        method: 'POST',
        auth: true,
        body: new FormData(),
        defaultErrorMessage: '重新识别作答图片失败，请稍后重试'
      })
    ).rejects.toMatchObject({
      message: '重新识别作答图片失败，请稍后重试',
      isNetworkError: true
    })
  })

  it('uses explicit accessToken when auth requests opt in to a token override', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' }
      })
    )
    vi.stubGlobal('fetch', fetchMock)

    await requestJson('/api/v1/auth/profile', {
      method: 'PUT',
      auth: true,
      accessToken: 'explicit-access-token',
      data: { name: '新昵称', avatar: '' }
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: 'Bearer explicit-access-token'
        })
      })
    )
  })
})
