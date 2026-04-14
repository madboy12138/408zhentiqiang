import { describe, expect, it } from 'vitest'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'

describe('exam definitions', () => {
  it('exposes workspaceCard metadata for every exam', () => {
    const exams = listExamDefinitions()

    expect(exams.length).toBeGreaterThan(0)

    exams.forEach((exam) => {
      expect(exam.workspaceCard).toMatchObject({
        title: expect.any(String),
        subtitle: expect.any(String),
        iconKey: expect.any(String),
        accentTone: expect.any(String)
      })
      expect(exam.workspaceCard.title.length).toBeGreaterThan(0)
      expect(exam.workspaceCard.subtitle.length).toBeGreaterThan(0)
      expect(exam.workspaceCard.iconKey.length).toBeGreaterThan(0)
      expect(exam.workspaceCard.accentTone.length).toBeGreaterThan(0)
    })
  })
})
