<script setup>
import { computed, toRef } from 'vue'
import HourglassSvg from './HourglassSvg.vue'
import { useExamCountdown } from '../../composables/useExamCountdown'

const props = defineProps({
  examCode: {
    type: String,
    default: ''
  },
  examTitle: {
    type: String,
    default: ''
  }
})

const examCodeRef = toRef(props, 'examCode')
const {
  ready,
  examDate,
  startedAt,
  daysRemaining,
  daysPersisted,
  phase,
  phaseLabel,
  topProgress,
  bottomProgress
} = useExamCountdown(examCodeRef)

function formatIsoDate(dateValue) {
  if (!dateValue) return ''
  const year = dateValue.getFullYear()
  const month = String(dateValue.getMonth() + 1).padStart(2, '0')
  const day = String(dateValue.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const examDateLabel = computed(() => formatIsoDate(examDate.value))
const startedLabel = computed(() => formatIsoDate(startedAt.value))

const headline = computed(() => {
  if (daysRemaining.value === null) return ''
  if (daysRemaining.value > 0) return `D-${daysRemaining.value}`
  if (daysRemaining.value === 0) return '今日开考'
  return `已过 ${Math.abs(daysRemaining.value)} 天`
})

const encouragement = computed(() => {
  switch (phase.value) {
    case 'baseline':
      return '还有充足的时间，把基础学扎实。'
    case 'strengthen':
      return '进入强化阶段，按计划把知识点织成网。'
    case 'sprint':
      return '冲刺期已到，回归真题与错题即可。'
    case 'final':
      return '保持节奏、别熬夜，临场状态比多一道题更重要。'
    case 'today':
      return '今日开考，放下焦虑，按训练稳稳作答。'
    case 'passed':
      return '考试已过，看看新一年的目标吧。'
    default:
      return ''
  }
})
</script>

<template>
  <section v-if="ready && examCode" class="countdown-card learn-glass-card" :class="`phase-${phase}`">
    <div class="countdown-art">
      <HourglassSvg
        size="lg"
        :top-progress="topProgress"
        :bottom-progress="bottomProgress"
        :phase="phase"
      />
    </div>

    <div class="countdown-body">
      <header class="countdown-header">
        <span class="phase-chip">{{ phaseLabel }}</span>
        <h2 class="countdown-headline">{{ headline }}</h2>
        <p class="countdown-subtitle">
          <span v-if="examTitle" class="subtitle-segment">{{ examTitle }}</span>
          <span v-else class="subtitle-segment">考研 {{ examCode }}</span>
          <span class="subtitle-dot" aria-hidden="true">·</span>
          <span class="subtitle-segment">{{ examDateLabel }} 开考</span>
        </p>
      </header>

      <p v-if="encouragement" class="countdown-encourage">{{ encouragement }}</p>

      <footer class="countdown-footer">
        <div v-if="daysPersisted !== null" class="footer-metric">
          <strong class="metric-value">{{ daysPersisted }}</strong>
          <span class="metric-label">已坚持备考（天）</span>
          <span v-if="startedLabel" class="metric-hint">自 {{ startedLabel }} 起</span>
        </div>
        <div v-else class="footer-metric footer-metric-muted">
          <span class="metric-label">登录后解锁「已坚持天数」打卡</span>
        </div>
      </footer>
    </div>
  </section>
</template>

<style scoped>
.countdown-card {
  display: grid;
  grid-template-columns: minmax(160px, 200px) minmax(0, 1fr);
  gap: 1.75rem;
  padding: 1.6rem 1.8rem;
  border-radius: 20px;
  background: linear-gradient(
    135deg,
    rgba(255, 255, 255, 0.92) 0%,
    rgba(239, 246, 255, 0.72) 100%
  );
  border: 1px solid rgba(59, 130, 246, 0.14);
  box-shadow: 0 18px 32px rgba(15, 23, 42, 0.06), inset 0 1px 0 rgba(255, 255, 255, 0.6);
  position: relative;
  overflow: hidden;
}

.countdown-card::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 15% 20%, rgba(96, 165, 250, 0.18), transparent 45%),
    radial-gradient(circle at 85% 80%, rgba(37, 99, 235, 0.12), transparent 50%);
  pointer-events: none;
}

.countdown-card.phase-strengthen {
  background: linear-gradient(
    135deg,
    rgba(240, 249, 255, 0.94) 0%,
    rgba(224, 242, 254, 0.78) 100%
  );
  border-color: rgba(14, 165, 233, 0.18);
}

.countdown-card.phase-sprint {
  background: linear-gradient(
    135deg,
    rgba(255, 247, 237, 0.94) 0%,
    rgba(254, 215, 170, 0.7) 100%
  );
  border-color: rgba(249, 115, 22, 0.22);
}

.countdown-card.phase-final {
  background: linear-gradient(
    135deg,
    rgba(254, 242, 242, 0.95) 0%,
    rgba(254, 202, 202, 0.7) 100%
  );
  border-color: rgba(220, 38, 38, 0.26);
}

.countdown-card.phase-today {
  background: linear-gradient(
    135deg,
    rgba(255, 251, 235, 0.96) 0%,
    rgba(253, 230, 138, 0.78) 100%
  );
  border-color: rgba(245, 158, 11, 0.3);
}

.countdown-card.phase-passed {
  background: linear-gradient(
    135deg,
    rgba(248, 250, 252, 0.96) 0%,
    rgba(226, 232, 240, 0.78) 100%
  );
  border-color: rgba(148, 163, 184, 0.3);
}

.countdown-art {
  display: grid;
  place-items: center;
  position: relative;
  z-index: 1;
}

.countdown-body {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  position: relative;
  z-index: 1;
}

.countdown-header {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.phase-chip {
  align-self: flex-start;
  padding: 0.25rem 0.75rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.04em;
  background: rgba(37, 99, 235, 0.1);
  color: #1d4ed8;
}

.countdown-card.phase-strengthen .phase-chip {
  background: rgba(14, 165, 233, 0.14);
  color: #0369a1;
}

.countdown-card.phase-sprint .phase-chip {
  background: rgba(249, 115, 22, 0.14);
  color: #9a3412;
}

.countdown-card.phase-final .phase-chip {
  background: rgba(220, 38, 38, 0.14);
  color: #991b1b;
}

.countdown-card.phase-today .phase-chip {
  background: rgba(245, 158, 11, 0.22);
  color: #78350f;
}

.countdown-card.phase-passed .phase-chip {
  background: rgba(148, 163, 184, 0.22);
  color: #475569;
}

.countdown-headline {
  margin: 0;
  font-size: clamp(2.4rem, 4vw, 3.2rem);
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #0f172a;
  font-variant-numeric: tabular-nums;
  line-height: 1.05;
}

.countdown-subtitle {
  margin: 0;
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  color: #475569;
  font-size: 0.95rem;
  font-weight: 600;
}

.subtitle-dot {
  color: #94a3b8;
}

.countdown-encourage {
  margin: 0;
  color: #334155;
  font-size: 0.95rem;
  line-height: 1.6;
}

.countdown-footer {
  margin-top: auto;
  padding-top: 0.9rem;
  border-top: 1px dashed rgba(148, 163, 184, 0.35);
}

.footer-metric {
  display: inline-flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.metric-value {
  font-size: 1.7rem;
  font-weight: 900;
  color: #1d4ed8;
  font-variant-numeric: tabular-nums;
}

.countdown-card.phase-sprint .metric-value {
  color: #c2410c;
}
.countdown-card.phase-final .metric-value {
  color: #b91c1c;
}
.countdown-card.phase-today .metric-value {
  color: #b45309;
}
.countdown-card.phase-passed .metric-value {
  color: #64748b;
}

.metric-label {
  color: #334155;
  font-size: 0.9rem;
  font-weight: 700;
}

.metric-hint {
  color: #94a3b8;
  font-size: 0.82rem;
}

.footer-metric-muted .metric-label {
  color: #64748b;
  font-weight: 600;
}

@media (max-width: 720px) {
  .countdown-card {
    grid-template-columns: 1fr;
    padding: 1.4rem;
  }
  .countdown-art {
    justify-self: center;
  }
}
</style>
