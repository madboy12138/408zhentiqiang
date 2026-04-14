import { describe, expect, it } from 'vitest'

import {
  ESSAY_RUBRIC_TEMPLATE_KEY,
  collectGradingRubricWarnings,
  hasRubricContent,
  normalizeGradingRubricDraft
} from '../../../src/admin/utils/gradingRubric'

describe('gradingRubric essay helpers', () => {
  it('normalizes essay draft into fixed dimensions', () => {
    const rubric = normalizeGradingRubricDraft(
      {
        subQuestions: [
          {
            label: '(1)',
            questionType: 'result',
            maxScore: 8,
            prompt: '观点明确',
            scoringPoints: []
          }
        ]
      },
      { questionType: 'essay' }
    )

    expect(rubric.templateKey).toBe(ESSAY_RUBRIC_TEMPLATE_KEY)
    expect(rubric.subQuestions).toHaveLength(4)
    expect(rubric.subQuestions.map((item) => item.label)).toEqual(['审题立意', '结构组织', '论证内容', '语言表达'])
    expect(rubric.subQuestions.every((item) => item.questionType === 'reasoning')).toBe(true)
    expect(rubric.extension.dimensions).toHaveLength(4)
  })

  it('treats untouched essay scaffold as empty content', () => {
    const rubric = normalizeGradingRubricDraft({}, { questionType: 'essay' })

    expect(hasRubricContent(rubric, { questionType: 'essay' })).toBe(false)
    expect(collectGradingRubricWarnings(rubric, { questionType: 'essay' })).toEqual(['当前还没有评分依据草稿。'])
  })
})
