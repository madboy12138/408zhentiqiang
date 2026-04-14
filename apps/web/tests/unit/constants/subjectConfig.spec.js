import { describe, expect, it } from 'vitest'
import { getLearningSectionConfig, getLearningSectionLabel } from '../../../src/constants/subjectConfig'

describe('subjectConfig', () => {
  it('returns 333 section icons and labels', () => {
    expect(getLearningSectionConfig('333')).toEqual([
      { key: 'principles', name: '教育学原理', icon: '📘', tone: 'principles' },
      { key: 'cn_history', name: '中国教育史', icon: '🏯', tone: 'cn_history' },
      { key: 'foreign_history', name: '外国教育史', icon: '🏛', tone: 'foreign_history' },
      { key: 'psychology', name: '教育心理学', icon: '🧠', tone: 'psychology' }
    ])
    expect(getLearningSectionLabel('333', 'psychology')).toBe('教育心理学')
  })
})
