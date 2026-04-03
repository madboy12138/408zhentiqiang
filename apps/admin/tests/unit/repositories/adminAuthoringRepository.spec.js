import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../src/repositories/adminApiClient.js', () => ({
  requestAdminJson: vi.fn()
}))

import { requestAdminJson } from '../../../src/repositories/adminApiClient.js'
import { getExistingQuestionDraft, searchExistingQuestions } from '../../../src/repositories/adminAuthoringRepository.js'

describe('adminAuthoringRepository', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('searches existing questions through the authoring search endpoint', async () => {
    requestAdminJson.mockResolvedValue({ items: [] })

    await searchExistingQuestions({ year: 2025, questionId: 8, subject: 'ds', keyword: '复杂度' }, 'token')

    expect(requestAdminJson).toHaveBeenCalledWith(
      '/api/v1/admin/authoring/search',
      expect.objectContaining({
        accessToken: 'token',
        query: {
          year: '2025',
          questionId: '8',
          subject: 'ds',
          keyword: '复杂度',
          limit: '120'
        }
      })
    )
  })

  it('loads existing drafts by questionUid', async () => {
    requestAdminJson.mockResolvedValue({ question: { questionUid: 'q_admin_authoring_1' } })

    await getExistingQuestionDraft('q_admin_authoring_1', 'token')

    expect(requestAdminJson).toHaveBeenCalledWith(
      '/api/v1/admin/authoring/q_admin_authoring_1',
      expect.objectContaining({
        accessToken: 'token'
      })
    )
  })
})
