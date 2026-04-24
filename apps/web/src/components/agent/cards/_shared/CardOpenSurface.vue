<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useSelectionAskAI } from '../../../../composables/agent/useSelectionAskAI'

const SURFACE_MODES = new Set(['canvas', 'immersive', 'modal'])

const props = defineProps({
  open: {
    type: Boolean,
    default: false
  },
  mode: {
    type: String,
    default: 'modal'
  },
  defaultMode: {
    type: String,
    default: 'modal'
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
  firstMessageDelayMs: {
    type: Number,
    default: 2500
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

const emit = defineEmits(['close', 'update:mode', 'canvas-user-message'])

let previousBodyOverflow = ''
let scrollLocked = false
let firstMessageTimer = 0

const canvasDraft = ref('')
const canvasMessages = ref([])
const showDelayedFirstMessage = ref(false)
const canvasInputRef = ref(null)
const immersiveContentRef = ref(null)

const safeMode = computed(() => {
  return SURFACE_MODES.has(props.mode) ? props.mode : 'modal'
})

const safeDefaultMode = computed(() => {
  return SURFACE_MODES.has(props.defaultMode) ? props.defaultMode : 'modal'
})

const isCanvas = computed(() => safeMode.value === 'canvas')
const isImmersive = computed(() => safeMode.value === 'immersive')
const surfaceTone = computed(() => props.summary?.tone || 'muted')
const title = computed(() => props.summary?.title || '学习卡片')
const kicker = computed(() => props.summary?.kicker || '卡片')
const modeToggleTarget = computed(() => {
  if (isImmersive.value) return ''
  if (isCanvas.value) return 'modal'
  if (safeDefaultMode.value === 'canvas') return 'canvas'
  return ''
})
const modeActionLabel = computed(() => {
  if (modeToggleTarget.value === 'modal') return '切换为浮层'
  if (modeToggleTarget.value === 'canvas') return '切回讨论'
  return ''
})
const delayedFirstMessage = computed(() => {
  const label = title.value || '这张卡'
  return `我先等你看完 ${label}，需要调整时直接告诉我。`
})
const selectionAsk = useSelectionAskAI({
  enabled: isImmersive,
  card: computed(() => props.card),
  containerRef: immersiveContentRef
})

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

function clearFirstMessageTimer() {
  if (!firstMessageTimer) return
  window.clearTimeout(firstMessageTimer)
  firstMessageTimer = 0
}

function cancelDelayedFirstMessage() {
  clearFirstMessageTimer()
  showDelayedFirstMessage.value = false
}

function scheduleDelayedFirstMessage() {
  cancelDelayedFirstMessage()
  if (!props.open || !isCanvas.value || typeof window === 'undefined') return
  firstMessageTimer = window.setTimeout(() => {
    firstMessageTimer = 0
    showDelayedFirstMessage.value = true
  }, Math.max(Number(props.firstMessageDelayMs || 0), 0))
}

function closeSurface() {
  emit('close')
}

function toggleMode() {
  if (!modeToggleTarget.value) return
  emit('update:mode', modeToggleTarget.value)
}

function handleKeydown(event) {
  if (event.key === 'Escape') {
    event.preventDefault()
    closeSurface()
  }
}

async function focusCanvasInput() {
  await nextTick()
  canvasInputRef.value?.focus?.()
}

function sendCanvasMessage() {
  const text = canvasDraft.value.trim()
  if (!text) return
  cancelDelayedFirstMessage()
  canvasMessages.value.push({ role: 'user', text })
  canvasDraft.value = ''
  emit('canvas-user-message', { cardId: props.card?.card_id, text })
}

function handleCanvasKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  event.preventDefault()
  sendCanvasMessage()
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

watch(
  () => [props.open, safeMode.value, props.card?.card_id],
  () => {
    canvasMessages.value = []
    canvasDraft.value = ''
    if (props.open && isCanvas.value) {
      scheduleDelayedFirstMessage()
      void focusCanvasInput()
      return
    }
    cancelDelayedFirstMessage()
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  cancelDelayedFirstMessage()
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
      @click.self="safeMode === 'modal' ? closeSurface() : null"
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
            <button
              v-if="modeActionLabel"
              type="button"
              class="surface-icon-button"
              :aria-label="modeActionLabel"
              :title="modeActionLabel"
              @click="toggleMode"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path v-if="modeToggleTarget === 'modal'" d="M5 5h14v14H5V5zm2 2v10h10V7H7zm2 2h6v2H9V9z" />
                <path v-else d="M4 5h16v14H4V5zm2 2v10h5V7H6zm7 0v10h5V7h-5z" />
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

        <div v-if="isCanvas" class="surface-content canvas-layout">
          <aside class="canvas-chat" aria-label="卡片讨论">
            <div class="canvas-thread learn-soft-scroll">
              <p v-if="showDelayedFirstMessage" class="canvas-message" data-role="assistant">
                {{ delayedFirstMessage }}
              </p>
              <p
                v-for="(message, index) in canvasMessages"
                :key="`${index}-${message.text}`"
                class="canvas-message"
                :data-role="message.role"
              >
                {{ message.text }}
              </p>
            </div>
            <form class="canvas-composer" @submit.prevent="sendCanvasMessage">
              <textarea
                ref="canvasInputRef"
                v-model="canvasDraft"
                rows="2"
                aria-label="继续讨论这张卡"
                placeholder="继续聊这张卡"
                @keydown="handleCanvasKeydown"
              />
              <button type="submit" class="canvas-send" :disabled="!canvasDraft.trim()" aria-label="发送">
                <svg viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M8 13 V3.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
                  <path d="M4.4 6.8 L8 3.2 L11.6 6.8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </button>
            </form>
          </aside>
          <main class="surface-card-pane learn-soft-scroll">
            <component
              :is="renderer"
              :card="card"
              :submit-action="submitAction"
              :start-practice-task="startPracticeTask"
              :start-review-task="startReviewTask"
              @request-close="closeSurface"
            />
          </main>
        </div>

        <div
          v-else
          ref="immersiveContentRef"
          class="surface-content"
          @mouseup="selectionAsk.captureSelection"
          @keyup="selectionAsk.captureSelection"
        >
          <component
            :is="renderer"
            :card="card"
            :submit-action="submitAction"
            :start-practice-task="startPracticeTask"
            :start-review-task="startReviewTask"
            @request-close="closeSurface"
          />
          <aside
            v-if="isImmersive && selectionAsk.visible.value"
            class="selection-ask-popover"
            :style="selectionAsk.positionStyle.value"
            aria-live="polite"
            @click.stop
            @mouseup.stop
            @keyup.stop
          >
            <header class="selection-ask-head">
              <span>已选择 {{ selectionAsk.selectionText.value.length }} 字</span>
              <button type="button" aria-label="关闭划选问 AI" @click="selectionAsk.close">
                <svg viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
                </svg>
              </button>
            </header>
            <button
              v-if="!selectionAsk.answerMd.value && !selectionAsk.errorText.value"
              type="button"
              class="selection-ask-action"
              :disabled="selectionAsk.asking.value"
              @click="selectionAsk.ask()"
            >
              {{ selectionAsk.asking.value ? '思考中...' : '问 AI 这段' }}
            </button>
            <p v-if="selectionAsk.answerMd.value" class="selection-ask-answer">
              {{ selectionAsk.answerMd.value }}
            </p>
            <div v-if="selectionAsk.errorText.value" class="selection-ask-error">
              <p>{{ selectionAsk.errorText.value }}</p>
              <button type="button" :disabled="selectionAsk.asking.value" @click="selectionAsk.retry">
                {{ selectionAsk.asking.value ? '重试中...' : '重试' }}
              </button>
            </div>
          </aside>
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

.card-open-overlay[data-mode='modal'] {
  align-items: center;
  justify-content: center;
}

.card-open-overlay[data-mode='canvas'],
.card-open-overlay[data-mode='immersive'] {
  align-items: stretch;
  justify-content: stretch;
  padding: 0;
}

.card-open-overlay[data-mode='canvas'] {
  background: var(--agent-paper);
  backdrop-filter: none;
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

.card-open-surface[data-mode='modal'] {
  width: min(720px, calc(100vw - 2.5rem));
  min-width: min(560px, calc(100vw - 2.5rem));
  max-height: min(760px, calc(100dvh - 2.5rem));
  border-radius: var(--agent-radius-lg);
}

.card-open-surface[data-mode='canvas'],
.card-open-surface[data-mode='immersive'] {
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

.surface-icon-button svg {
  width: 1rem;
  height: 1rem;
  fill: currentColor;
}

.surface-content {
  min-width: 0;
  min-height: 0;
  overflow: auto;
  padding: 0.85rem;
}

.card-open-surface[data-mode='immersive'] .surface-content {
  width: min(1040px, 100%);
  margin: 0 auto;
}

.canvas-layout {
  display: grid;
  grid-template-columns: minmax(18rem, 45fr) minmax(24rem, 55fr);
  gap: 0;
  overflow: hidden;
  padding: 0;
}

.canvas-chat {
  min-width: 0;
  min-height: 0;
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto;
  border-right: 1px solid var(--agent-line);
  background: var(--agent-white);
}

.canvas-thread {
  min-height: 0;
  overflow: auto;
  display: grid;
  align-content: start;
  gap: 0.65rem;
  padding: 1rem;
}

.canvas-message {
  width: fit-content;
  max-width: 88%;
  margin: 0;
  padding: 0.68rem 0.78rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-paper);
  color: var(--agent-ink);
  font-size: 0.9rem;
  line-height: 1.55;
}

.canvas-message[data-role='user'] {
  justify-self: end;
  background: var(--agent-ink);
  border-color: var(--agent-ink);
  color: var(--agent-paper);
}

.canvas-composer {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 0.5rem;
  padding: 0.8rem;
  border-top: 1px solid var(--agent-line);
  background: var(--agent-white);
}

.canvas-composer textarea {
  width: 100%;
  min-height: 2.8rem;
  max-height: 8rem;
  resize: vertical;
  padding: 0.65rem 0.7rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
  color: var(--agent-ink);
  font: inherit;
  line-height: 1.45;
}

.canvas-composer textarea:focus {
  outline: none;
  border-color: var(--agent-plan);
  box-shadow: 0 0 0 3px rgba(24, 95, 165, 0.1);
}

.canvas-send {
  width: 2.45rem;
  height: 2.45rem;
  display: inline-grid;
  place-items: center;
  border: 0;
  border-radius: 999px;
  background: var(--agent-ink);
  color: var(--agent-paper);
  cursor: pointer;
}

.canvas-send:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.canvas-send svg {
  width: 1rem;
  height: 1rem;
}

.surface-card-pane {
  min-width: 0;
  min-height: 0;
  overflow: auto;
  padding: 1rem;
  background: var(--agent-paper);
}

.selection-ask-popover {
  position: fixed;
  z-index: 30;
  width: min(22rem, calc(100vw - 1.5rem));
  display: grid;
  gap: 0.55rem;
  padding: 0.72rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: var(--agent-ink);
  box-shadow: 0 18px 44px rgba(15, 23, 42, 0.2);
}

.selection-ask-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.65rem;
  color: var(--agent-ink-3);
  font-size: 0.78rem;
  font-weight: 750;
}

.selection-ask-head button {
  width: 1.65rem;
  height: 1.65rem;
  display: inline-grid;
  place-items: center;
  border: 1px solid var(--agent-line);
  border-radius: 999px;
  background: var(--agent-white);
  color: var(--agent-ink-3);
  cursor: pointer;
}

.selection-ask-head svg {
  width: 0.8rem;
  height: 0.8rem;
}

.selection-ask-action,
.selection-ask-error button {
  min-height: 2.2rem;
  padding: 0 0.76rem;
  border: 0;
  border-radius: 999px;
  background: var(--agent-ink);
  color: var(--agent-paper);
  font-size: 0.82rem;
  font-weight: 800;
  cursor: pointer;
}

.selection-ask-action:disabled,
.selection-ask-error button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.selection-ask-answer,
.selection-ask-error p {
  margin: 0;
  color: var(--agent-ink-2);
  font-size: 0.84rem;
  line-height: 1.55;
  white-space: pre-wrap;
}

.selection-ask-error {
  display: grid;
  justify-items: start;
  gap: 0.5rem;
}

.selection-ask-error p {
  color: var(--agent-alert);
}

.surface-content :deep(.plan-card),
.surface-content :deep(.wrong-book-card),
.surface-content :deep(.practice-question-card),
.surface-content :deep(.review-question-card) {
  box-shadow: none;
}

@media (max-width: 720px) {
  .card-open-overlay[data-mode='modal'] {
    align-items: center;
    justify-content: center;
    padding: 0.5rem;
  }

  .card-open-surface[data-mode='modal'] {
    width: calc(100vw - 1rem);
    min-width: 0;
    max-height: calc(100dvh - 1rem);
    border-radius: var(--agent-radius-md);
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
