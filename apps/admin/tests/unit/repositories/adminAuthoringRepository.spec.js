import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../src/repositories/adminApiClient.js', () => ({
  requestAdminJson: vi.fn()
}))

import { requestAdminJson } from '../../../src/repositories/adminApiClient.js'
import { loadExistingQuestionDraft } from '../../../src/repositories/adminAuthoringRepository.js'

describe('adminAuthoringRepository', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('loads authoring drafts with camelCase query parameters', async () => {
    requestAdminJson.mockResolvedValue({ question: { questionId: 8 } })

    await loadExistingQuestionDraft({ year: 2025, questionId: 8 }, 'token')

    expect(requestAdminJson).toHaveBeenCalledWith(
      '/api/v1/admin/authoring/load',
      expect.objectContaining({
        accessToken: 'token',
        query: {
          year: '2025',
          questionId: '8'
        }
      })
    )
  })
})
