<script setup>
import { toRef } from 'vue'
import { useConnectionBadge } from '../../composables/agent/useConnectionBadge'

const props = defineProps({
  status: { type: String, required: true },
  detail: { type: String, default: '' },
  isLoggedIn: { type: Boolean, default: false },
  activeFallback: { type: String, default: '' },
  unauthenticatedFallback: { type: String, default: '未登录' }
})

const { label, tone, detail: detailText } = useConnectionBadge(toRef(props, 'status'), {
  detail: toRef(props, 'detail'),
  isLoggedIn: toRef(props, 'isLoggedIn'),
  activeFallback: toRef(props, 'activeFallback'),
  unauthenticatedFallback: toRef(props, 'unauthenticatedFallback')
})
</script>

<template>
  <div class="connection-badge">
    <span class="status-pill" :data-tone="tone">{{ label }}</span>
    <span class="status-detail">{{ detailText }}</span>
  </div>
</template>

<style scoped>
.connection-badge {
  display: grid;
  justify-items: end;
  gap: 0.25rem;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.55rem;
  border: 1px solid transparent;
  border-radius: 999px;
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
}

.status-pill[data-tone='success'] {
  color: var(--agent-video);
  background: var(--agent-video-bg);
  border-color: rgba(29, 158, 117, 0.2);
}

.status-pill[data-tone='warning'] {
  color: var(--agent-warn);
  background: var(--agent-warn-bg);
  border-color: rgba(239, 159, 39, 0.24);
}

.status-pill[data-tone='danger'] {
  color: var(--agent-alert);
  background: var(--agent-alert-bg);
  border-color: rgba(226, 75, 74, 0.2);
}

.status-pill[data-tone='muted'] {
  color: var(--agent-ink-3);
  background: var(--agent-paper);
  border-color: var(--agent-line);
}

.status-detail {
  max-width: 22rem;
  font-size: 0.82rem;
  color: var(--agent-ink-3);
  text-align: right;
}

@media (max-width: 720px) {
  .connection-badge {
    justify-items: start;
  }

  .status-detail {
    text-align: left;
  }
}
</style>
