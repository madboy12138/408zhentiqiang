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
  background: #f8fafc;
  color: #0f172a;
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
  background: #fffbeb;
  color: #92400e;
}

.exam-timer.danger {
  background: #fff1f2;
  color: #b91c1c;
}
</style>
