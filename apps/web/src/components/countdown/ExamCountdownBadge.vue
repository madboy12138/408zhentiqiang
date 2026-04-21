<script setup>
import { computed, toRef } from 'vue'
import HourglassSvg from './HourglassSvg.vue'
import { useExamCountdown } from '../../composables/useExamCountdown'

const props = defineProps({
  examCode: {
    type: String,
    default: ''
  }
})

const examCodeRef = toRef(props, 'examCode')
const {
  ready,
  daysRemaining,
  phase,
  phaseLabel,
  topProgress,
  bottomProgress
} = useExamCountdown(examCodeRef)

const dayLabel = computed(() => {
  if (daysRemaining.value === null) return ''
  if (daysRemaining.value > 0) return `D-${daysRemaining.value}`
  if (daysRemaining.value === 0) return 'D-Day'
  return `已过 ${Math.abs(daysRemaining.value)} 天`
})

const tooltip = computed(() => {
  if (!phaseLabel.value || daysRemaining.value === null) return ''
  return `${phaseLabel.value} · 距考试 ${daysRemaining.value} 天`
})
</script>

<template>
  <div v-if="ready && examCode" class="countdown-badge" :class="`phase-${phase}`" :title="tooltip">
    <HourglassSvg
      class="badge-hourglass"
      size="sm"
      :top-progress="topProgress"
      :bottom-progress="bottomProgress"
      :phase="phase"
    />
    <span class="badge-days">{{ dayLabel }}</span>
  </div>
</template>

<style scoped>
.countdown-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  height: 2.4rem;
  padding: 0 0.95rem 0 0.55rem;
  border-radius: 999px;
  border: 1px solid rgba(37, 99, 235, 0.18);
  background: rgba(37, 99, 235, 0.08);
  color: var(--learn-primary-strong, #1d4ed8);
  font-size: 0.85rem;
  font-weight: 800;
  letter-spacing: 0.02em;
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  transition: transform 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
  cursor: default;
  user-select: none;
}

.countdown-badge:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.14);
}

.badge-hourglass {
  flex: 0 0 auto;
}

.badge-days {
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.countdown-badge.phase-strengthen {
  border-color: rgba(14, 165, 233, 0.25);
  background: rgba(14, 165, 233, 0.1);
  color: #0369a1;
}

.countdown-badge.phase-sprint {
  border-color: rgba(249, 115, 22, 0.3);
  background: rgba(249, 115, 22, 0.12);
  color: #9a3412;
}

.countdown-badge.phase-final {
  border-color: rgba(220, 38, 38, 0.3);
  background: rgba(220, 38, 38, 0.1);
  color: #991b1b;
}

.countdown-badge.phase-today {
  border-color: rgba(245, 158, 11, 0.4);
  background: rgba(245, 158, 11, 0.14);
  color: #78350f;
}

.countdown-badge.phase-passed {
  border-color: rgba(148, 163, 184, 0.35);
  background: rgba(148, 163, 184, 0.14);
  color: #475569;
}

@media (max-width: 640px) {
  .countdown-badge {
    padding: 0 0.7rem;
    font-size: 0.78rem;
  }
  .badge-hourglass {
    display: none;
  }
}
</style>
