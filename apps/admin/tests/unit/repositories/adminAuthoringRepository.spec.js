import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../src/repositories/adminApiClient.js', () => ({
  requestAdminJson: vi.fn()
}))

import { requestAdminJson } from '../../../src/repositories/adminApiClient.js'
import {
  getAuthoringMetadata,
  getExistingQuestionDraft,
  searchExistingQuestions
} from '../../../src/repositories/adminAuthoringRepository.js'

describe('adminAuthoringRepository', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('searches existing questions through the authoring search endpoint', async () => {
    requestAdminJson.mockResolvedValue({ items: [] })

    await searchExistingQuestions({ examCode: '408', year: 2025, questionId: 8, section: 'ds', keyword: '复杂度' }, 'token')

    expect(requestAdminJson).toHaveBeenCalledWith(
      '/api/v1/admin/authoring/search',
      expect.objectContaining({
        accessToken: 'token',
        query: {
          examCode: '408',
          year: '2025',
          questionId: '8',
          section: 'ds',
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

  it('loads dynamic authoring metadata by exam and section', async () => {
    requestAdminJson.mockResolvedValue({ items: [] })

    await getAuthoringMetadata({ examCode: '396', section: 'writing' }, 'token')

    expect(requestAdminJson).toHaveBeenCalledWith(
      '/api/v1/admin/authoring/metadata',
      expect.objectContaining({
        accessToken: 'token',
        query: {
          examCode: '396',
          section: 'writing'
        }
      })
    )
  })
})
