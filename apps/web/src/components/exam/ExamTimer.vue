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
  <div class="exam-timer learn-chip" :class="toneClass">
    <span class="timer-label">剩余时间</span>
    <strong class="timer-value">{{ formattedTime }}</strong>
  </div>
</template>

<style scoped>
.exam-timer {
  display: inline-flex;
  align-items: center;
  gap: 0.62rem;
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
  border-color: rgba(251, 191, 36, 0.24);
  background: linear-gradient(180deg, rgba(255, 247, 237, 0.98) 0%, rgba(255, 237, 213, 0.9) 100%);
  color: #92400e;
}

.exam-timer.danger {
  border-color: rgba(248, 113, 113, 0.24);
  background: linear-gradient(180deg, rgba(255, 241, 242, 0.98) 0%, rgba(254, 226, 226, 0.9) 100%);
  color: #b91c1c;
}
</style>
