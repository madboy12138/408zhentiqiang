import { describe, expect, it } from 'vitest'
import { reviewPointLine, reviewSecondaryLine } from '../../../src/utils/examReviewPresentation'

describe('examReviewPresentation', () => {
  it('renders canonical syllabus point names for review items', () => {
    const item = {
      sectionLabel: '高等数学',
      pointIds: ['303-AM-2-1']
    }

    expect(reviewPointLine(item)).toBe('一元函数微分学')
    expect(reviewSecondaryLine(item)).toBe('高等数学 · 一元函数微分学')
  })
})
