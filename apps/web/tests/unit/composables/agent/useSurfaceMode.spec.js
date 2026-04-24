import { describe, expect, it } from 'vitest'

import {
  createEffectiveSurfaceMode,
  resolveDefaultSurfaceMode
} from '../../../../src/composables/agent/useSurfaceMode.js'

describe('useSurfaceMode helpers', () => {
  it('maps discussion cards to canvas mode', () => {
    expect(resolveDefaultSurfaceMode({ card_type: 'plan_card', state: 'active' })).toBe('canvas')
    expect(resolveDefaultSurfaceMode({ card_type: 'concept_explanation_card', state: 'active' })).toBe('canvas')
    expect(resolveDefaultSurfaceMode({ card_type: 'self_assessment', state: 'active' })).toBe('canvas')
  })

  it('maps active question cards to immersive and submitted questions to modal', () => {
    expect(resolveDefaultSurfaceMode({ card_type: 'question_card', state: 'active' })).toBe('immersive')
    expect(resolveDefaultSurfaceMode({ card_type: 'diagnostic_test', state: 'active' })).toBe('immersive')
    expect(resolveDefaultSurfaceMode({ card_type: 'question_card', state: 'submitted' })).toBe('modal')
  })

  it('downgrades canvas to modal on narrow screens and keeps immersive unchanged', () => {
    expect(createEffectiveSurfaceMode('canvas', 640)).toBe('modal')
    expect(createEffectiveSurfaceMode('immersive', 640)).toBe('immersive')
    expect(createEffectiveSurfaceMode('canvas', 1024)).toBe('canvas')
  })
})
