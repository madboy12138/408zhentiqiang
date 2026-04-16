import { describe, expect, it } from 'vitest'
import {
  getDefaultLearningSection,
  getLearningSectionConfig,
  getLearningSectionLabel
} from '../../../src/constants/subjectConfig'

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

  it('returns 396 section icons and labels', () => {
    expect(getLearningSectionConfig('396')).toEqual([
      { key: 'math', name: '数学基础', icon: '∑', tone: 'math' },
      { key: 'logic', name: '逻辑推理', icon: '◎', tone: 'logic' },
      { key: 'writing', name: '写作', icon: '✍', tone: 'writing' }
    ])
    expect(getDefaultLearningSection('396')).toBe('math')
    expect(getLearningSectionLabel('396', 'writing')).toBe('写作')
  })

  it('returns 199 section icons and labels', () => {
    expect(getLearningSectionConfig('199')).toEqual([
      { key: 'math', name: '数学基础', icon: '∑', tone: 'math' },
      { key: 'logic', name: '逻辑推理', icon: '◎', tone: 'logic' },
      { key: 'writing', name: '写作', icon: '✍', tone: 'writing' }
    ])
    expect(getDefaultLearningSection('199')).toBe('math')
    expect(getLearningSectionLabel('199', 'logic')).toBe('逻辑推理')
  })

  it('returns 301 section icons and labels', () => {
    expect(getLearningSectionConfig('301')).toEqual([
      { key: 'advanced_math', name: '高等数学', icon: '∫', tone: 'advanced_math' },
      { key: 'linear_algebra', name: '线性代数', icon: '⊞', tone: 'linear_algebra' },
      { key: 'probability', name: '概率论与数理统计', icon: 'P', tone: 'probability' }
    ])
    expect(getDefaultLearningSection('301')).toBe('advanced_math')
    expect(getLearningSectionLabel('301', 'probability')).toBe('概率论与数理统计')
  })

  it('returns 302 section icons without probability', () => {
    expect(getLearningSectionConfig('302')).toEqual([
      { key: 'advanced_math', name: '高等数学', icon: '∫', tone: 'advanced_math' },
      { key: 'linear_algebra', name: '线性代数', icon: '⊞', tone: 'linear_algebra' }
    ])
    expect(getDefaultLearningSection('302')).toBe('advanced_math')
  })

  it('does not fall back to 408 when examCode is missing or invalid', () => {
    expect(getLearningSectionConfig('')).toEqual([])
    expect(getLearningSectionConfig('999')).toEqual([])
    expect(getDefaultLearningSection('')).toBe('')
    expect(getDefaultLearningSection('999')).toBe('')
    expect(getLearningSectionLabel('', 'ds')).toBe('ds')
    expect(getLearningSectionLabel('999', 'math')).toBe('math')
  })
})
