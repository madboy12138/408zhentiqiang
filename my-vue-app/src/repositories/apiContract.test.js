import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../services/apiClient', () => ({
  requestJson: vi.fn()
}))

vi.mock('./adminApiClient', () => ({
  requestAdminJson: vi.fn()
}))

import { requestJson } from '../services/apiClient'
import { loadExistingQuestionDraft } from './adminAuthoringRepository'
import { requestAdminJson } from './adminApiClient'
import { submitAnswerRecord } from './answerRepository'
import { fetchComments } from './commentsRepository'

describe('repository API contracts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('submits answers with camelCase request fields only', async () => {
    requestJson.mockResolvedValue({ ok: true })

    await submitAnswerRecord({
      questionUid: 'q-answer',
      selectedOption: 'A',
      subjectiveAnswer: 'text'
    })

    expect(requestJson).toHaveBeenCalledWith(
      '/api/v1/answers/submit',
      expect.objectContaining({
        method: 'POST',
        auth: true,
        data: {
          questionUid: 'q-answer',
          selectedOption: 'A',
          subjectiveAnswer: 'text'
        }
      })
    )
  })

  it('fetches comments with a camelCase query parameter', async () => {
    requestJson.mockResolvedValue({ items: [] })

    await fetchComments({ questionUid: 'q-comments' })

    const [, options] = requestJson.mock.calls[0]
    expect(options.auth).toBe(true)
    expect(options.query).toBeInstanceOf(URLSearchParams)
    expect(options.query.toString()).toBe('questionUid=q-comments')
  })

  it('loads admin authoring drafts with camelCase query parameters', async () => {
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
