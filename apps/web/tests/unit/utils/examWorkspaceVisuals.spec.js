import { describe, expect, it } from 'vitest'
import {
  WORKSPACE_ACCENT_STYLES,
  buildWorkspaceAccentStyle,
  buildWorkspaceDisplayCard,
  getWorkspaceCardByExamCode,
  getWorkspaceVisualByExamCode,
  resolveWorkspaceAccentPalette
} from '../../../src/utils/examWorkspaceVisuals'

describe('examWorkspaceVisuals', () => {
  it('returns stable workspace card metadata for known exam codes', () => {
    const workspaceCard = getWorkspaceCardByExamCode('408')

    expect(workspaceCard).toMatchObject({
      title: '408 计科',
      iconKey: 'cpu-core',
      accentTone: 'blue'
    })
  })

  it('falls back to blue accent palette when tone is missing or unknown', () => {
    expect(resolveWorkspaceAccentPalette()).toEqual(WORKSPACE_ACCENT_STYLES.blue)
    expect(resolveWorkspaceAccentPalette({ accentTone: 'unknown-tone' })).toEqual(WORKSPACE_ACCENT_STYLES.blue)
  })

  it('builds CSS variables from the workspace accent tone', () => {
    expect(buildWorkspaceAccentStyle({ accentTone: 'indigo' })).toMatchObject({
      '--card-accent': '#5b5bd6',
      '--card-accent-strong': '#4338ca',
      '--card-illustration-alt': '#a855f7'
    })
  })

  it('returns both palette and css variables for the current exam', () => {
    const visual = getWorkspaceVisualByExamCode('396')

    expect(visual.workspaceCard).toMatchObject({
      iconKey: 'finance-graph',
      accentTone: 'indigo'
    })
    expect(visual.accentPalette).toEqual(WORKSPACE_ACCENT_STYLES.indigo)
    expect(visual.accentStyle['--card-accent']).toBe(WORKSPACE_ACCENT_STYLES.indigo.accent)
  })

  it('builds display card metadata without defaulting unknown exam codes', () => {
    expect(buildWorkspaceDisplayCard('333')).toMatchObject({
      code: '333',
      title: '333 教综',
      subtitle: '教育综合',
      iconKey: 'book-sprout',
      accentTone: 'teal',
      categoryLabel: '专业课',
      accentStyle: expect.objectContaining({
        '--card-accent': WORKSPACE_ACCENT_STYLES.teal.accent
      })
    })
    expect(buildWorkspaceDisplayCard('')).toBeNull()
    expect(buildWorkspaceDisplayCard('unknown')).toBeNull()
  })
})
