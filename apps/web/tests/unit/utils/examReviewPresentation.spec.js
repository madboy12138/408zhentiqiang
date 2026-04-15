import { describe, expect, it } from 'vitest'
import { reviewPointLine, reviewSecondaryLine } from '../../../src/utils/examReviewPresentation'

describe('examReviewPresentation', () => {
  it('renders 333 section and point names for review items', () => {
    const item = {
      sectionLabel: '教育心理学',
      pointIds: ['PSY-2-1']
    }

    expect(reviewPointLine(item)).toBe('学习动机与成败归因')
    expect(reviewSecondaryLine(item)).toBe('教育心理学 · 学习动机与成败归因')
  })
})
