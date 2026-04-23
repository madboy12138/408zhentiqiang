<script setup>
import { computed, ref } from 'vue'
import MarkdownPart from '../parts/MarkdownPart.vue'

const props = defineProps({
  card: {
    type: Object,
    required: true
  },
  submitAction: {
    type: Function,
    default: null
  }
})

const liked = ref(false)

const payload = computed(() => props.card?.payload || {})
const actions = computed(() => Array.isArray(props.card?.actions) ? props.card.actions : [])
const helpfulAction = computed(() => actions.value.find((action) => action?.action_id === 'mark_helpful'))
const practiceAction = computed(() => actions.value.find((action) => action?.action_id === 'practice_with_concept'))
const explanationText = computed(() => String(payload.value.explanation_md || ''))
const pointTitle = computed(() => String(payload.value.point_name || payload.value.point_id || '概念讲解'))
const subjectLabel = computed(() => String(payload.value.subject || ''))
const chapterLabel = computed(() => String(payload.value.chapter || ''))
const isInTodayPlan = computed(() => Boolean(payload.value.in_today_plan))
const isShared = computed(() => Boolean(payload.value.is_shared))
const alignmentLabel = computed(() => {
  const labels = {
    pending: '待记录',
    aligned: '计划内',
    ad_hoc_nearby: '临近计划',
    ad_hoc_far: '临时学习'
  }
  return labels[String(payload.value.alignment || '')] || '概念学习'
})
const practiceDisabledReason = computed(() => {
  return String(practiceAction.value?.disabled_reason || 'Slice 10 上线后启用')
})

function toggleHelpful() {
  liked.value = !liked.value
}
</script>

<template>
  <article class="concept-explanation-card" :data-liked="liked ? 'true' : 'false'">
    <header class="card-head">
      <div class="title-block">
        <p class="card-kicker">Concept explanation</p>
        <h3>{{ pointTitle }}</h3>
        <p class="meta-line">
          <span v-if="subjectLabel">{{ subjectLabel }}</span>
          <span v-if="chapterLabel">{{ chapterLabel }}</span>
        </p>
      </div>
      <div class="badge-group">
        <span v-if="isShared" class="state-badge tone-shared">通用版</span>
        <span class="state-badge">{{ alignmentLabel }}</span>
        <span v-if="isInTodayPlan" class="state-badge tone-plan">今日计划</span>
      </div>
    </header>

    <MarkdownPart :text="explanationText" />

    <footer class="card-foot">
      <button
        v-if="helpfulAction"
        type="button"
        class="secondary-btn"
        :aria-pressed="liked ? 'true' : 'false'"
        @click="toggleHelpful"
      >
        {{ liked ? '已标记有帮助' : (helpfulAction.label || '有帮助') }}
      </button>
      <button
        v-if="practiceAction"
        type="button"
        class="primary-btn"
        disabled
        :title="practiceDisabledReason"
      >
        {{ practiceAction.label || '刷 3 题巩固' }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.concept-explanation-card {
  display: grid;
  gap: 0.8rem;
  padding: 0.95rem;
  border: 1px solid color-mix(in srgb, var(--agent-video) 18%, var(--agent-line));
  border-left: 3px solid var(--agent-video);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: var(--agent-ink);
  box-shadow: var(--agent-shadow-card);
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
}

.title-block {
  min-width: 0;
}

.card-kicker {
  margin: 0;
  color: var(--agent-video);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.card-head h3 {
  margin: 0.12rem 0 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.04rem;
  line-height: 1.35;
}

.meta-line {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.55rem;
  margin: 0.28rem 0 0;
  color: var(--agent-ink-3);
  font-size: 0.82rem;
}

.badge-group {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.4rem;
}

.state-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-video-bg);
  color: var(--agent-video);
  font-size: 0.8rem;
  font-weight: 800;
  white-space: nowrap;
}

.state-badge.tone-plan {
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
}

.state-badge.tone-shared {
  background: var(--agent-paper);
  color: var(--agent-ink-3);
}

.card-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

.primary-btn,
.secondary-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 700;
}

.primary-btn {
  border: 1px solid rgba(29, 158, 117, 0.22);
  background: var(--agent-video);
  color: var(--agent-white);
}

.secondary-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink-2);
  cursor: pointer;
}

.secondary-btn[aria-pressed='true'] {
  border-color: rgba(29, 158, 117, 0.28);
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

@media (max-width: 720px) {
  .card-head {
    display: grid;
  }

  .badge-group {
    justify-content: flex-start;
  }
}
</style>
