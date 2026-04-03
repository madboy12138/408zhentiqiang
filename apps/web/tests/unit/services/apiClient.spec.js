import { beforeEach, describe, expect, it, vi } from 'vitest'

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

  it('maps fetch rejections to the caller fallback message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(
      requestJson('/api/v1/exams/sessions/7/answers/q-subjective/ocr', {
        method: 'POST',
        auth: true,
        body: new FormData(),
        defaultErrorMessage: '主观题 OCR 识别失败，请稍后重试'
      })
    ).rejects.toMatchObject({
      message: '主观题 OCR 识别失败，请稍后重试',
      isNetworkError: true
    })
  })
})
