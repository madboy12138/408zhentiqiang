<script setup>
import { computed, onBeforeUnmount, watch } from 'vue'

const SURFACE_MODES = new Set(['drawer', 'modal', 'fullscreen'])

const props = defineProps({
  open: {
    type: Boolean,
    default: false
  },
  mode: {
    type: String,
    default: 'drawer'
  },
  defaultMode: {
    type: String,
    default: 'drawer'
  },
  card: {
    type: Object,
    required: true
  },
  renderer: {
    type: [Object, Function, String],
    required: true
  },
  summary: {
    type: Object,
    default: () => ({})
  },
  submitAction: {
    type: Function,
    default: null
  },
  startPracticeTask: {
    type: Function,
    default: null
  },
  startReviewTask: {
    type: Function,
    default: null
  }
})

const emit = defineEmits(['close', 'update:mode'])

let previousBodyOverflow = ''
let scrollLocked = false

const safeMode = computed(() => {
  return SURFACE_MODES.has(props.mode) ? props.mode : 'drawer'
})

const safeDefaultMode = computed(() => {
  return SURFACE_MODES.has(props.defaultMode) ? props.defaultMode : 'drawer'
})

const isFullscreen = computed(() => safeMode.value === 'fullscreen')
const surfaceTone = computed(() => props.summary?.tone || 'muted')
const title = computed(() => props.summary?.title || '学习卡片')
const kicker = computed(() => props.summary?.kicker || '卡片')
const modeActionLabel = computed(() => (isFullscreen.value ? '还原打开形态' : '升级为全屏'))

function lockBodyScroll() {
  if (scrollLocked || typeof document === 'undefined') return
  previousBodyOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  scrollLocked = true
}

function unlockBodyScroll() {
  if (!scrollLocked || typeof document === 'undefined') return
  document.body.style.overflow = previousBodyOverflow
  previousBodyOverflow = ''
  scrollLocked = false
}

function closeSurface() {
  emit('close')
}

function toggleFullscreen() {
  emit('update:mode', isFullscreen.value ? safeDefaultMode.value : 'fullscreen')
}

function handleKeydown(event) {
  if (event.key === 'Escape') {
    event.preventDefault()
    closeSurface()
  }
}

watch(
  () => props.open,
  (open) => {
    if (typeof document === 'undefined') return
    if (open) {
      lockBodyScroll()
      document.addEventListener('keydown', handleKeydown)
      return
    }
    unlockBodyScroll()
    document.removeEventListener('keydown', handleKeydown)
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  unlockBodyScroll()
  if (typeof document !== 'undefined') {
    document.removeEventListener('keydown', handleKeydown)
  }
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="card-open-overlay"
      :data-mode="safeMode"
      :data-tone="surfaceTone"
      @click.self="closeSurface"
    >
      <section
        class="card-open-surface"
        :data-mode="safeMode"
        :data-tone="surfaceTone"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
      >
        <header class="surface-topbar">
          <div class="surface-title-block">
            <span class="surface-kicker">{{ kicker }}</span>
            <h2 class="surface-title">{{ title }}</h2>
          </div>
          <div class="surface-actions">
            <span class="surface-disabled-tooltip" title="钉住稍后支持">
              <button
                type="button"
                class="surface-icon-button"
                disabled
                aria-label="钉住稍后支持"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M14 3l7 7-3 1.2-4.8 4.8.3 4.5-1 1L8 17l-4.5 4.5-1-1L7 16 2.5 11.5l1-1L8 10.8 12.8 6 14 3z" />
                </svg>
              </button>
            </span>
            <button
              type="button"
              class="surface-icon-button"
              :aria-label="modeActionLabel"
              :title="modeActionLabel"
              @click="toggleFullscreen"
            >
              <svg v-if="isFullscreen" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M9 3v6H3V7h2.6L3.8 5.2l1.4-1.4L7 5.6V3h2zm6 0h2v2.6l1.8-1.8 1.4 1.4L18.4 7H21v2h-6V3zM3 15h6v6H7v-2.6l-1.8 1.8-1.4-1.4L5.6 17H3v-2zm12 0h6v2h-2.6l1.8 1.8-1.4 1.4-1.8-1.8V21h-2v-6z" />
              </svg>
              <svg v-else viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 3h7v2H6.4l4.3 4.3-1.4 1.4L5 6.4V10H3V3zm11 0h7v7h-2V6.4l-4.3 4.3-1.4-1.4L17.6 5H14V3zM5 17.6l4.3-4.3 1.4 1.4L6.4 19H10v2H3v-7h2v3.6zm14 0V14h2v7h-7v-2h3.6l-4.3-4.3 1.4-1.4 4.3 4.3z" />
              </svg>
            </button>
            <button
              type="button"
              class="surface-icon-button"
              aria-label="关闭卡片"
              title="关闭卡片"
              @click="closeSurface"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M6.4 5L12 10.6 17.6 5 19 6.4 13.4 12 19 17.6 17.6 19 12 13.4 6.4 19 5 17.6 10.6 12 5 6.4 6.4 5z" />
              </svg>
            </button>
          </div>
        </header>
        <div class="surface-content">
          <component
            :is="renderer"
            :card="card"
            :submit-action="submitAction"
            :start-practice-task="startPracticeTask"
            :start-review-task="startReviewTask"
          />
        </div>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.card-open-overlay {
  position: fixed;
  inset: 0;
  z-index: 2400;
  display: flex;
  min-width: 0;
  padding: 1.25rem;
  background: rgba(26, 24, 20, 0.38);
  backdrop-filter: blur(5px);
}

.card-open-overlay[data-mode='drawer'] {
  align-items: stretch;
  justify-content: flex-end;
}

.card-open-overlay[data-mode='modal'] {
  align-items: center;
  justify-content: center;
}

.card-open-overlay[data-mode='fullscreen'] {
  align-items: stretch;
  justify-content: stretch;
  padding: 0;
}

.card-open-surface {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  min-width: 0;
  border: 1px solid var(--agent-line);
  background: var(--agent-paper);
  color: var(--agent-ink);
  box-shadow: 0 24px 80px rgba(26, 24, 20, 0.22);
  overflow: hidden;
}

.card-open-surface[data-mode='drawer'] {
  width: min(480px, calc(100vw - 2.5rem));
  max-height: calc(100dvh - 2.5rem);
  border-radius: var(--agent-radius-lg);
}

.card-open-surface[data-mode='modal'] {
  width: min(720px, calc(100vw - 2.5rem));
  max-height: min(760px, calc(100dvh - 2.5rem));
  border-radius: var(--agent-radius-lg);
}

.card-open-surface[data-mode='fullscreen'] {
  width: 100vw;
  height: 100dvh;
  border: 0;
  border-radius: 0;
}

.surface-topbar {
  position: sticky;
  top: 0;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  min-width: 0;
  padding: 0.78rem 0.9rem;
  border-bottom: 1px solid var(--agent-line);
  background: color-mix(in srgb, var(--agent-paper) 94%, var(--agent-white));
}

.surface-title-block {
  display: grid;
  gap: 0.18rem;
  min-width: 0;
}

.surface-kicker {
  width: fit-content;
  max-width: 100%;
  padding: 0.18rem 0.5rem;
  border-radius: 6px;
  background: var(--agent-line-2);
  color: var(--agent-ink-3);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 800;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-open-surface[data-tone='plan'] .surface-kicker {
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
}

.card-open-surface[data-tone='test'] .surface-kicker {
  background: var(--agent-test-bg);
  color: var(--agent-test);
}

.card-open-surface[data-tone='reading'] .surface-kicker {
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.card-open-surface[data-tone='review'] .surface-kicker {
  background: var(--agent-note-bg);
  color: var(--agent-note);
}

.card-open-surface[data-tone='wrong'] .surface-kicker {
  background: var(--agent-wrong-bg);
  color: var(--agent-wrong);
}

.surface-title {
  margin: 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1rem;
  font-weight: 700;
  line-height: 1.28;
  overflow-wrap: anywhere;
}

.surface-actions {
  display: flex;
  align-items: center;
  flex: 0 0 auto;
  gap: 0.35rem;
}

.surface-icon-button {
  width: 2rem;
  height: 2rem;
  display: inline-grid;
  place-items: center;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-white);
  color: var(--agent-ink);
  cursor: pointer;
}

.surface-icon-button:hover:not(:disabled) {
  border-color: var(--agent-ink);
}

.surface-icon-button:focus-visible {
  outline: none;
  border-color: var(--agent-plan);
  box-shadow: 0 0 0 3px rgba(24, 95, 165, 0.14);
}

.surface-icon-button:disabled {
  color: var(--agent-ink-3);
  cursor: not-allowed;
  opacity: 0.58;
}

.surface-icon-button svg {
  width: 1rem;
  height: 1rem;
  fill: currentColor;
}

.surface-disabled-tooltip {
  display: inline-grid;
  place-items: center;
}

.surface-content {
  min-width: 0;
  min-height: 0;
  overflow: auto;
  padding: 0.85rem;
}

.card-open-surface[data-mode='fullscreen'] .surface-content {
  width: min(1040px, 100%);
  margin: 0 auto;
}

.surface-content :deep(.plan-card),
.surface-content :deep(.wrong-book-card),
.surface-content :deep(.practice-question-card),
.surface-content :deep(.review-question-card) {
  box-shadow: none;
}

@media (max-width: 720px) {
  .card-open-overlay[data-mode='drawer'],
  .card-open-overlay[data-mode='modal'] {
    align-items: flex-end;
    justify-content: stretch;
    padding: 0;
  }

  .card-open-surface[data-mode='drawer'],
  .card-open-surface[data-mode='modal'] {
    width: 100vw;
    max-height: 88dvh;
    border-right: 0;
    border-bottom: 0;
    border-left: 0;
    border-radius: var(--agent-radius-lg) var(--agent-radius-lg) 0 0;
  }

  .surface-topbar {
    align-items: flex-start;
    padding: 0.75rem;
  }

  .surface-actions {
    gap: 0.25rem;
  }

  .surface-icon-button {
    width: 1.9rem;
    height: 1.9rem;
  }

  .surface-content {
    padding: 0.75rem;
  }
}
</style>
