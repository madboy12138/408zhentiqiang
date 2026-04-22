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
  font-size: 0.78rem;
  font-weight: 700;
}

.status-pill[data-tone='success'] {
  color: #166534;
  background: #f0fdf4;
  border-color: rgba(34, 197, 94, 0.2);
}

.status-pill[data-tone='warning'] {
  color: #92400e;
  background: #fffbeb;
  border-color: rgba(245, 158, 11, 0.22);
}

.status-pill[data-tone='danger'] {
  color: #991b1b;
  background: #fef2f2;
  border-color: rgba(239, 68, 68, 0.18);
}

.status-pill[data-tone='muted'] {
  color: #475569;
  background: #f8fafc;
  border-color: rgba(148, 163, 184, 0.18);
}

.status-detail {
  max-width: 22rem;
  font-size: 0.82rem;
  color: #64748b;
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
