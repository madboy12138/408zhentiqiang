<script setup>
import { computed } from 'vue'

const props = defineProps({
  remainingSeconds: {
    type: Number,
    default: 0
  }
})

const toneClass = computed(() => {
  if (props.remainingSeconds <= 300) return 'danger'
  if (props.remainingSeconds <= 1800) return 'warn'
  return 'steady'
})

const formattedTime = computed(() => {
  const safeSeconds = Math.max(Number(props.remainingSeconds || 0), 0)
  const hours = String(Math.floor(safeSeconds / 3600)).padStart(2, '0')
  const minutes = String(Math.floor((safeSeconds % 3600) / 60)).padStart(2, '0')
  const seconds = String(safeSeconds % 60).padStart(2, '0')
  return `${hours}:${minutes}:${seconds}`
})
</script>

<template>
  <div class="exam-timer" :class="toneClass">
    <span class="timer-label">剩余时间</span>
    <strong class="timer-value">{{ formattedTime }}</strong>
  </div>
</template>

<style scoped>
.exam-timer {
  display: inline-flex;
  align-items: center;
  gap: 0.62rem;
  padding: 0.55rem 0.8rem;
  border-radius: 16px;
  border: 1px solid color-mix(in srgb, var(--card-accent) 14%, #e2e8f0 86%);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, color-mix(in srgb, var(--card-accent) 6%, #f8fafc 94%) 100%);
  color: #0f172a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 8px 16px rgba(15, 23, 42, 0.05);
}

.timer-label {
  font-size: 0.76rem;
  color: #64748b;
  font-weight: 700;
}

.timer-value {
  font-size: 0.98rem;
  letter-spacing: 0.08em;
  font-family: ui-monospace, SFMono-Regular, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
  font-variant-numeric: tabular-nums;
}

.exam-timer.warn {
  border-color: rgba(251, 191, 36, 0.3);
  background: #fffbeb;
  color: #92400e;
}

.exam-timer.danger {
  border-color: rgba(248, 113, 113, 0.28);
  background: #fff1f2;
  color: #b91c1c;
}
</style>
