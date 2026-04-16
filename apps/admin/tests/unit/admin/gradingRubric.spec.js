import { describe, expect, it } from 'vitest'

import {
  BLANK_RUBRIC_TEMPLATE_KEY,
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

  it('normalizes blank rubric draft into fixed formula schema', () => {
    const rubric = normalizeGradingRubricDraft(
      {
        extension: {
          correctAnswer: ' \\frac{1}{2} ',
          acceptedAliases: '0.5\n\\dfrac{1}{2}',
          gradingNotes: ' 只做规则判分。 '
        }
      },
      { questionType: 'blank' }
    )

    expect(rubric.templateKey).toBe(BLANK_RUBRIC_TEMPLATE_KEY)
    expect(rubric.subQuestions).toEqual([])
    expect(rubric.extension).toEqual({
      inputMode: 'formula_editor',
      normalizationProfile: 'formula_latex_v1',
      correctAnswer: '\\frac{1}{2}',
      acceptedAliases: ['0.5', '\\dfrac{1}{2}'],
      gradingNotes: '只做规则判分。'
    })
    expect(hasRubricContent(rubric, { questionType: 'blank' })).toBe(true)
  })

  it('reports empty blank rubric draft as missing content', () => {
    const rubric = normalizeGradingRubricDraft({}, { questionType: 'blank' })

    expect(hasRubricContent(rubric, { questionType: 'blank' })).toBe(false)
    expect(collectGradingRubricWarnings(rubric, { questionType: 'blank' })).toEqual(['当前还没有评分依据草稿。'])
  })
})
