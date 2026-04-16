import { describe, expect, it } from 'vitest'
import {
  normalizeFormulaLatexV1,
  scoreBlankFormulaSubmission
} from '@408zhentiqiang/frontend-shared/formula'

describe('formula normalization', () => {
  it('normalizes delimiters, wrappers and trailing zeros', () => {
    expect(normalizeFormulaLatexV1('$\\left(1.5000\\right)$')).toBe('(1.5)')
    expect(normalizeFormulaLatexV1('\\dfrac{1.0}{2.00}')).toBe('\\frac{1}{2}')
  })

  it('scores blank answers by normalized correct answer or alias', () => {
    expect(
      scoreBlankFormulaSubmission('$\\dfrac{1.0}{2.00}$', {
        correctAnswer: '\\frac{1}{2}',
        acceptedAliases: ['0.5']
      })
    ).toMatchObject({
      matchStatus: 'matched',
      matchedAnswer: '\\frac{1}{2}',
      isCorrect: true
    })

    expect(
      scoreBlankFormulaSubmission('0.500', {
        correctAnswer: '\\frac{1}{2}',
        acceptedAliases: ['0.5']
      })
    ).toMatchObject({
      matchStatus: 'matched',
      matchedAnswer: '0.5',
      isCorrect: true
    })

    expect(
      scoreBlankFormulaSubmission('\\frac{2}{3}', {
        correctAnswer: '\\frac{1}{2}',
        acceptedAliases: ['0.5']
      })
    ).toMatchObject({
      matchStatus: 'unmatched',
      isCorrect: false
    })
  })
})
