import { computed, onBeforeUnmount, ref, watch } from 'vue'

export const SURFACE_MODES = Object.freeze(['canvas', 'immersive', 'modal'])

const CANVAS_CARD_TYPES = new Set([
  'plan_card',
  'plan_adjustment_card',
  'session_summary',
  'practice_summary',
  'review_summary',
  'concept_explanation_card',
  'wrong_book_card',
  'daily_retrospective',
  'self_assessment'
])

const IMMERSIVE_CARD_TYPES = new Set([
  'question_card',
  'practice_question',
  'review_question',
  'diagnostic_test'
])

const NARROW_BREAKPOINT = 720

function normalizeMode(mode) {
  return SURFACE_MODES.includes(mode) ? mode : 'modal'
}

function resolveQuestionMode(card) {
  const state = String(card?.state || '')
  if (state === 'submitted' || state === 'completed') return 'modal'
  return 'immersive'
}

export function resolveDefaultSurfaceMode(card) {
  const cardType = String(card?.card_type || '')
  if (IMMERSIVE_CARD_TYPES.has(cardType)) return resolveQuestionMode(card)
  if (CANVAS_CARD_TYPES.has(cardType)) return 'canvas'
  return 'modal'
}

export function createEffectiveSurfaceMode(mode, viewportWidth) {
  const normalized = normalizeMode(mode)
  if (normalized === 'canvas' && Number(viewportWidth || 0) <= NARROW_BREAKPOINT) {
    return 'modal'
  }
  return normalized
}

export function useSurfaceMode(cardRef) {
  const viewportWidth = ref(typeof window === 'undefined' ? 1280 : window.innerWidth)
  const requestedMode = ref('modal')

  const defaultMode = computed(() => resolveDefaultSurfaceMode(cardRef.value))
  const effectiveMode = computed(() => createEffectiveSurfaceMode(requestedMode.value, viewportWidth.value))

  function setMode(mode) {
    requestedMode.value = normalizeMode(mode)
  }

  function resetMode() {
    requestedMode.value = defaultMode.value
  }

  function handleResize() {
    viewportWidth.value = window.innerWidth
  }

  if (typeof window !== 'undefined') {
    window.addEventListener('resize', handleResize)
  }

  watch(
    defaultMode,
    (mode) => {
      requestedMode.value = mode
    },
    { immediate: true }
  )

  onBeforeUnmount(() => {
    if (typeof window !== 'undefined') {
      window.removeEventListener('resize', handleResize)
    }
  })

  return {
    defaultMode,
    effectiveMode,
    requestedMode,
    resetMode,
    setMode,
    viewportWidth
  }
}
