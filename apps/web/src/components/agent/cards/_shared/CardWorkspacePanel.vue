<script setup>
import { computed, onBeforeUnmount, onMounted } from 'vue'

const props = defineProps({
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
  },
  askCurrentCard: {
    type: Function,
    default: null
  }
})

const emit = defineEmits(['close'])

const title = computed(() => props.summary?.title || '学习卡片')
const kicker = computed(() => props.summary?.kicker || '卡片')
const tone = computed(() => props.summary?.tone || 'muted')

function closePanel() {
  emit('close')
}

function handleKeydown(event) {
  if (event.key !== 'Escape') return
  event.preventDefault()
  closePanel()
}

onMounted(() => {
  if (typeof document !== 'undefined') {
    document.addEventListener('keydown', handleKeydown)
  }
})

onBeforeUnmount(() => {
  if (typeof document !== 'undefined') {
    document.removeEventListener('keydown', handleKeydown)
  }
})
</script>

<template>
  <section class="card-workspace-panel" :data-tone="tone" aria-label="卡片详情">
    <header class="workspace-panel-topbar">
      <div class="workspace-title-block">
        <span class="workspace-kicker">{{ kicker }}</span>
        <h2>{{ title }}</h2>
      </div>
      <button type="button" class="workspace-close-btn" aria-label="关闭卡片详情" @click="closePanel">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M6.4 5L12 10.6 17.6 5 19 6.4 13.4 12 19 17.6 17.6 19 12 13.4 6.4 19 5 17.6 10.6 12 5 6.4 6.4 5z" />
        </svg>
      </button>
    </header>

    <div class="workspace-card-scroll learn-soft-scroll">
      <component
        :is="renderer"
        :card="card"
        :submit-action="submitAction"
        :start-practice-task="startPracticeTask"
        :start-review-task="startReviewTask"
        :ask-current-card="askCurrentCard"
        @request-close="closePanel"
      />
    </div>

    <div class="workspace-thread-slot">
      <slot />
    </div>
  </section>
</template>

<style scoped>
.card-workspace-panel {
  min-width: 0;
  min-height: 0;
  display: grid;
  grid-template-rows: auto minmax(18rem, auto) auto;
  gap: 0;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-lg);
  background: var(--agent-white);
  color: var(--agent-ink);
  overflow: hidden;
  box-shadow: var(--agent-shadow-soft);
}

.workspace-panel-topbar {
  position: sticky;
  top: 0;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  min-width: 0;
  padding: 0.85rem 0.95rem;
  border-bottom: 1px solid var(--agent-line);
  background: color-mix(in srgb, var(--agent-white) 94%, var(--agent-paper));
}

.workspace-title-block {
  min-width: 0;
  display: grid;
  gap: 0.22rem;
}

.workspace-title-block h2 {
  margin: 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.05rem;
  font-weight: 650;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

.workspace-kicker {
  width: fit-content;
  max-width: 100%;
  padding: 0.18rem 0.5rem;
  border-radius: 6px;
  background: var(--agent-line-2);
  color: var(--agent-ink-3);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 800;
  text-transform: uppercase;
}

.card-workspace-panel[data-tone='plan'] .workspace-kicker {
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
}

.card-workspace-panel[data-tone='test'] .workspace-kicker {
  background: var(--agent-test-bg);
  color: var(--agent-test);
}

.card-workspace-panel[data-tone='reading'] .workspace-kicker {
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.card-workspace-panel[data-tone='review'] .workspace-kicker {
  background: var(--agent-note-bg);
  color: var(--agent-note);
}

.card-workspace-panel[data-tone='wrong'] .workspace-kicker {
  background: var(--agent-wrong-bg);
  color: var(--agent-wrong);
}

.workspace-close-btn {
  flex: 0 0 auto;
  display: inline-grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border: 1px solid var(--agent-line);
  border-radius: 999px;
  background: var(--agent-paper);
  color: var(--agent-ink);
  cursor: pointer;
}

.workspace-close-btn:hover {
  border-color: var(--agent-ink);
}

.workspace-close-btn:focus-visible {
  outline: none;
  border-color: var(--agent-plan);
  box-shadow: 0 0 0 3px rgba(24, 95, 165, 0.14);
}

.workspace-close-btn svg {
  width: 1rem;
  height: 1rem;
  fill: currentColor;
}

.workspace-card-scroll {
  min-width: 0;
  min-height: 0;
  overflow: auto;
  padding: 0.95rem;
  background: linear-gradient(180deg, var(--agent-white) 0%, rgba(250, 247, 240, 0.38) 100%);
}

.workspace-thread-slot {
  display: grid;
  gap: 0.9rem;
  min-width: 0;
  padding: 0 0.95rem 0.95rem;
}

.workspace-card-scroll :deep(.plan-card),
.workspace-card-scroll :deep(.wrong-book-card),
.workspace-card-scroll :deep(.practice-question-card),
.workspace-card-scroll :deep(.review-question-card) {
  box-shadow: none;
}

@media (max-width: 720px) {
  .card-workspace-panel {
    border-radius: var(--agent-radius-md);
  }

  .workspace-panel-topbar,
  .workspace-card-scroll,
  .workspace-thread-slot {
    padding-right: 0.75rem;
    padding-left: 0.75rem;
  }
}
</style>
