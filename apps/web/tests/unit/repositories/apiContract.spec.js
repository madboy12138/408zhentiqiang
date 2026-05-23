import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../src/services/apiClient', () => ({
  requestJson: vi.fn()
}))

import { requestJson } from '../../../src/services/apiClient'
import { submitAnswerRecord } from '../../../src/repositories/answerRepository'
import { retryExamSubjectiveAnswerOcr, saveExamAnswer, uploadExamSubjectiveAnswerImage } from '../../../src/repositories/examRepository'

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

  it('saves exam subjective answers with explicit answer mode', async () => {
    requestJson.mockResolvedValue({ answer: { questionUid: 'q-subjective' } })

    await saveExamAnswer(7, 'q-subjective', {
      selectedOption: '',
      subjectiveAnswer: 'text',
      subjectiveAnswerMode: 'text',
      isMarked: true
    })

    expect(requestJson).toHaveBeenCalledWith(
      '/api/v1/exams/sessions/7/answers/q-subjective',
      expect.objectContaining({
        method: 'PUT',
        auth: true,
        data: {
          selectedOption: '',
          subjectiveAnswer: 'text',
          subjectiveAnswerMode: 'text',
          isMarked: true
        }
      })
    )
  })

  it('uploads exam subjective answer images with multipart payload', async () => {
    requestJson.mockResolvedValue({
      message: 'ok',
      attachment: {
        url: 'http://test/ocr.png',
        filename: 'ocr.png',
        contentType: 'image/png',
        size: 12,
        uploadedAt: '2026-04-02T00:00:00Z'
      }
    })

    const file = new File(['png'], 'ocr.png', { type: 'image/png' })
    await uploadExamSubjectiveAnswerImage(7, 'q-subjective', file)

    expect(requestJson).toHaveBeenCalledWith(
      '/api/v1/exams/sessions/7/answers/q-subjective/image',
      expect.objectContaining({
        method: 'POST',
        auth: true,
        body: expect.any(FormData)
      })
    )
  })

  it('retries exam subjective OCR without uploading a new image', async () => {
    requestJson.mockResolvedValue({
      message: 'queued',
      queued: true,
      answer: { questionUid: 'q-subjective', subjectiveAnswerMode: 'image' }
    })

    await retryExamSubjectiveAnswerOcr(7, 'q-subjective')

    expect(requestJson).toHaveBeenCalledWith(
      '/api/v1/exams/sessions/7/answers/q-subjective/ocr/retry',
      expect.objectContaining({
        method: 'POST',
        auth: true
      })
    )
  })
})
